"""Runs the boot camp schedule: loads Boot Camp enrollments, works out what
each is due (bootcamp.schedule), sends it and makes the step moves. Then it
sends the partner outreach that's due (bootcamp.partners), in batches.

send_bootcamp_messages runs it hourly. It also runs for one enrollment as soon
as something happens to it (a seat, a submitted form, a step or status change),
and for a session when its partner outreach is turned on, after that change
commits. Running it twice sends nothing new."""

import contextvars
import logging
from dataclasses import dataclass, field
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from pipeline import mail as pipeline_mail
from pipeline import services as pipeline_services
from pipeline.models import Enrollment, Step

from . import (
    applicant_forms,
    calendar,
    mail,
    partners,
    schedule,
    services,
    touchpoints,
)
from .models import BootCampSession, FormRequest, Message

logger = logging.getLogger(__name__)

# Set while a run is going, so the step moves it makes don't start runs of their own
_running = contextvars.ContextVar("bootcamp_runner", default=False)

# How long after ending an enrollment is still loaded, for the drop-out email
ENDED_WITHIN = timedelta(days=30)
SURVEY_LINE = (
    "If you haven't yet, please fill out the [pre-course survey]({link}) so we "
    "can learn about your goals for the course."
)
REMINDER_PREFIX = "Reminder: "


@dataclass
class Action:
    enrollment: object
    kind: str  # "email" or "move"
    what: str  # the touchpoint key, or the step title
    session: object = None
    error: str = ""

    def __str__(self) -> str:
        who = self.enrollment.label
        if self.kind == "email":
            what = touchpoints.BY_KEY[self.what].label
        else:
            what = f"move to {self.what}"
        session = f" ({self.session.label})" if self.session else ""
        error = f": {self.error}" if self.error else ""
        return f"{who}: {what}{session}{error}"


@dataclass
class Result:
    enabled: bool = True
    sent: list = field(default_factory=list)
    moved: list = field(default_factory=list)
    failed: list = field(default_factory=list)


def _one_to_one(obj, name):
    try:
        return getattr(obj, name)
    except ObjectDoesNotExist:
        return None


def load(now, enrollment=None, session=None) -> list:
    """schedule.State for each Boot Camp enrollment that may be due something:
    open ones, and ended ones still in reach of the drop-out email or the
    post-course survey. For one enrollment or one session's seats, every one,
    ended or not. Four queries, however many there are."""
    today = timezone.localdate(now)
    enrollments = Enrollment.objects.filter(flow__slug=services.FLOW_SLUG)
    if enrollment is None and session is None:
        enrollments = enrollments.filter(
            Q(ended_at__isnull=True)
            | Q(ended_at__gte=now - ENDED_WITHIN)
            | Q(
                bootcamp_seat__session__end_date__gte=today
                - timedelta(days=schedule.POST_COURSE_UNTIL + 1)
            )
        )
    enrollments = enrollments.select_related(
        "person__profile",
        "flow",
        "current_step",
        "bootcamp_seat__session__instructor",
        "bootcamp_automation",
    ).order_by("pk")
    if enrollment is not None:
        enrollments = enrollments.filter(pk=getattr(enrollment, "pk", enrollment))
    if session is not None:
        enrollments = enrollments.filter(
            bootcamp_seat__session=getattr(session, "pk", session)
        )
    enrollments = list(enrollments)
    ids = [e.pk for e in enrollments]
    messages, requests = {}, {}
    for message in Message.objects.filter(enrollment_id__in=ids):
        key = (message.touchpoint, message.session_id, message.key_suffix)
        messages.setdefault(message.enrollment_id, {})[key] = message
    for form_request in FormRequest.objects.filter(enrollment_id__in=ids):
        key = (form_request.kind, form_request.session_id)
        requests.setdefault(form_request.enrollment_id, {})[key] = form_request
    states = []
    for e in enrollments:
        seat = _one_to_one(e, "bootcamp_seat")
        pause = _one_to_one(e, "bootcamp_automation")
        states.append(
            schedule.State(
                enrollment=e,
                reachable=pipeline_mail.is_reachable(e.person),
                paused=bool(pause and pause.paused),
                session=seat.session if seat else None,
                seated_at=seat.created_at if seat else None,
                requests=requests.get(e.pk, {}),
                messages=messages.get(e.pk, {}),
            )
        )
    return states


def run(
    now=None, enrollment=None, session=None, dry_run=False, assume_enabled=False
) -> Result:
    """Send what's due and make the step moves, for every Boot Camp enrollment,
    or one enrollment, or the people seated in one session; then, unless it's
    for one enrollment, the partner outreach due for every session or that
    one. dry_run changes nothing and ignores the BOOTCAMP_AUTOMATION_ENABLED
    switch; assume_enabled (dry runs only) also treats every session's
    applicant emails and partner outreach as switched on."""
    if not (settings.BOOTCAMP_AUTOMATION_ENABLED or dry_run):
        return Result(enabled=False)
    now = now or timezone.now()
    result = Result()
    token = _running.set(True)
    try:
        states = load(now, enrollment, session)
        upcoming = upcoming_sessions(now)
        for state in states:
            if dry_run and assume_enabled and state.session is not None:
                state.session.applicant_emails_enabled = True
            _run_one(state, now, upcoming, result, dry_run)
        if enrollment is None:
            _run_partners(now, session, result, dry_run, assume_enabled)
    finally:
        _running.reset(token)
    return result


def _run_one(state, now, upcoming, result, dry_run):
    emails, moves = schedule.due(state, now)
    emails = [item for item in emails if not schedule.blocked(state, item)]
    for item in schedule.pick(state, emails, now):
        action = Action(state.enrollment, "email", item.touchpoint, item.session)
        if dry_run:
            result.sent.append(action)
            continue
        try:
            message = _send(state, item, upcoming, now)
        except Exception as error:
            logger.exception(
                "Boot camp email %s to enrollment %s failed",
                item.touchpoint,
                state.enrollment.pk,
            )
            action.error = str(error) or error.__class__.__name__
            result.failed.append(action)
            continue
        if message is not None:
            result.sent.append(action)
    for move in moves:
        if not schedule.can_move(state, move):
            continue
        action = Action(state.enrollment, "move", move.step, move.session)
        if dry_run:
            result.moved.append(action)
            continue
        try:
            _move(state, move)
        except Exception as error:
            logger.exception(
                "Boot camp move to %s for enrollment %s failed",
                move.step,
                state.enrollment.pk,
            )
            action.error = str(error) or error.__class__.__name__
            result.failed.append(action)
            continue
        result.moved.append(action)


def _outreach_sessions(now, session, assume_enabled) -> list:
    sessions = BootCampSession.objects.filter(
        start_date__gt=timezone.localdate(now)
    ).order_by("start_date")
    if session is not None:
        sessions = sessions.filter(pk=getattr(session, "pk", session))
    if not assume_enabled:
        return list(sessions.filter(partner_outreach_enabled=True))
    sessions = list(sessions)
    for candidate in sessions:
        if not candidate.partner_outreach_enabled:
            candidate.partner_outreach_started_at = now
    return sessions


def _run_partners(now, session, result, dry_run, assume_enabled):
    """Send each partner at most one email this run, and at most
    BOOTCAMP_PARTNER_BATCH in all; the rest go in later runs. The
    announcement goes whatever the hour, because turning outreach on starts
    it; reminders only in send hours."""
    sessions = _outreach_sessions(now, session, assume_enabled)
    if not sessions:
        return
    enrollments = list(partners.recipients())
    sent = partners.sent_to([e.pk for e in enrollments])
    budget = settings.BOOTCAMP_PARTNER_BATCH
    in_hours = schedule.in_send_hours(now)
    flyers = {}
    for enrollment in enrollments:
        if budget <= 0:
            break
        for candidate in sessions:
            key = partners.due(enrollment, candidate, sent.get(enrollment.pk, []), now)
            if key is None or (key != partners.ANNOUNCEMENT and not in_hours):
                continue
            budget -= 1
            action = Action(enrollment, "email", key, candidate)
            if dry_run:
                result.sent.append(action)
                break
            try:
                if candidate.pk not in flyers:
                    flyers[candidate.pk] = partners.flyer(candidate)
                message = mail.send(
                    enrollment,
                    key,
                    candidate,
                    partners.values(candidate),
                    attachments=[flyers[candidate.pk]],
                    now=now,
                )
            except Exception as error:
                logger.exception(
                    "Boot camp partner email %s to enrollment %s failed",
                    key,
                    enrollment.pk,
                )
                action.error = str(error) or error.__class__.__name__
                result.failed.append(action)
                break
            if message is not None:
                result.sent.append(action)
            break


def next_session_text(upcoming, session=None) -> str:
    """'starts Tuesday, March 30, 2027' for the next session after session, or
    'will be announced soon'"""
    for candidate in upcoming:
        if session is None or candidate.start_date > session.start_date:
            return "starts " + applicant_forms.long_date(candidate.start_date)
    return "will be announced soon"


def _values(state, item, upcoming) -> dict:
    person, session = state.enrollment.person, item.session
    values = (
        applicant_forms.copy_values(session, person)
        if session
        else {"first_name": person.first_name}
    )
    values["next_session"] = next_session_text(upcoming, session)
    values["discord_url"] = settings.BOOTCAMP_DISCORD_URL
    return values


def survey_line(state) -> str:
    """The pre-course survey line, while it isn't submitted"""
    if state.submitted(schedule.Kind.PRE_COURSE):
        return ""
    form_request = applicant_forms.request_form(
        state.enrollment, schedule.Kind.PRE_COURSE, state.session
    )
    return SURVEY_LINE.format(link=applicant_forms.form_link(form_request))


def upcoming_sessions(now) -> list:
    return list(
        BootCampSession.objects.filter(start_date__gt=timezone.localdate(now)).order_by(
            "start_date"
        )
    )


def _send(state, item, upcoming, now, actor=None):
    enrollment, session = state.enrollment, item.session
    values = _values(state, item, upcoming)
    attachments = ()
    form_request = None
    kind = schedule.FORM_KIND.get(item.touchpoint)
    if kind:
        form_request = applicant_forms.request_form(enrollment, kind, session)
        values["form_link"] = applicant_forms.form_link(form_request)
    if "survey_line" in touchpoints.BY_KEY[item.touchpoint].placeholders:
        values["survey_line"] = survey_line(state)
    if item.touchpoint == "confirmation":
        attachments = [calendar.attachment(session, session.invite_sequence)]
        values["calendar_link"] = calendar.google_link(session)
    message = mail.send(
        enrollment,
        item.touchpoint,
        session,
        values,
        key_suffix=item.key_suffix,
        attachments=attachments,
        subject_prefix=REMINDER_PREFIX if item.key_suffix and kind else "",
        actor=actor,
        now=now,
    )
    if message is None:
        return None
    if form_request is not None:
        form_request.sent_at = message.sent_at
        form_request.save(update_fields=["sent_at"])
    if item.touchpoint == "commitment_request":
        applicant_forms.mark_sent(enrollment, actor)
    return message


@transaction.atomic
def _move(state, move):
    enrollment = state.enrollment
    step = Step.objects.get(phase__flow=enrollment.flow_id, title=move.step)
    if move.unseat:
        services.assign_session(enrollment, None, None)
    pipeline_services.move_to_step(
        enrollment, step, None, from_step=enrollment.current_step
    )


def run_for(enrollment):
    """Run for one enrollment now, unless a run is already going (it handles
    the enrollment itself). Errors are logged, never raised."""
    if _running.get():
        return
    try:
        run(enrollment=enrollment)
    except Exception:
        logger.exception(
            "Boot camp run for enrollment %s failed", getattr(enrollment, "pk", "")
        )


def after_change(enrollment, change):
    """pipeline.services AFTER_CHANGE_HOOKS entry: already after the commit"""
    if settings.BOOTCAMP_AUTOMATION_ENABLED and services.is_boot_camp(enrollment):
        run_for(enrollment.pk)


def run_for_session(session):
    """Run for one session now (its seated people and its partner outreach).
    Errors are logged, never raised."""
    if _running.get():
        return
    try:
        run(session=session)
    except Exception:
        logger.exception(
            "Boot camp run for session %s failed", getattr(session, "pk", session)
        )


def session_on_commit(session):
    """Run for session once the current transaction commits"""
    pk = session.pk
    transaction.on_commit(lambda: run_for_session(pk))


def on_commit(enrollment):
    """Run for enrollment once the current transaction commits"""
    pk = enrollment.pk
    transaction.on_commit(lambda: run_for(pk))
