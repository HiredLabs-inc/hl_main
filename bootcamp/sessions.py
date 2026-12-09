"""What the staff session pages show and do: the roster, giving seats to
waitlisted people, partner outreach status, email previews, CSV exports and
the session update email."""

import csv
from collections import Counter
from dataclasses import dataclass, field
from datetime import time, timedelta

from django.conf import settings
from django.db.models import Count, Q
from django.urls import reverse
from django.utils import timezone

from hlagents.models import Lead
from hlagents.services import FLOW_SLUGS, PARTNER_STEP
from pipeline.models import Enrollment
from userprofile.signup import absolute_url

from . import (
    applicant_forms,
    calendar,
    mail,
    partners,
    runner,
    schedule,
    services,
    touchpoints,
)
from .models import (
    DAY_NAMES,
    BootCampSession,
    EmailTemplate,
    FormRequest,
    FormResponse,
    FormTemplate,
    Message,
    _clock,
    parse_class_days,
)
from .panel import notes
from .rendering import render

Kind = FormTemplate.Kind
PRIORITY_STEP = "Priority Enrollment - Next Cycle"
SAMPLE_NAME = "Alex"
SAMPLE_UNSUBSCRIBE_URL = "https://hiredlabs.org/bootcamp/partners/unsubscribe/sample/"
# Session details that people who are confirmed are told about when they change
DETAIL_FIELDS = (
    "start_date",
    "end_date",
    "class_days",
    "class_start_time",
    "class_end_time",
    "meeting_url",
    "location_note",
    "instructor",
)


def sessions_with_counts():
    """Every session, latest first, with seat and confirmed counts"""
    confirmed = Q(
        seats__enrollment__current_step__title__in=(
            services.CONFIRMED_STEP,
            schedule.ACTIVE_STEP,
        )
    )
    return BootCampSession.objects.annotate(
        seat_total=Count("seats"), confirmed_total=Count("seats", filter=confirmed)
    ).order_by("-start_date")


# Roster


def _local_day(moment):
    return timezone.localtime(moment).date() if moment else None


def _on(word, moment) -> str:
    """'Sent Jan 3'"""
    day = timezone.localtime(moment)
    return f"{word} {day:%b} {day.day}"


def _form_status(state, kind) -> str:
    form_request = state.request(kind)
    if form_request is None:
        return ""
    if form_request.submitted_at:
        return _on("Submitted", form_request.submitted_at)
    if form_request.sent_at:
        return _on("Sent", form_request.sent_at)
    return "Link made"


def _commitment_status(state) -> str:
    form_request = state.request(Kind.COMMITMENT)
    if form_request and form_request.submitted_at:
        return _on("Submitted", form_request.submitted_at)
    for key, word in (
        ("commitment_final", "Final reminder"),
        ("commitment_reminder", "Reminded"),
    ):
        message = state.sent(key, state.session)
        if message is not None:
            return _on(word, message.sent_at)
    asked = schedule.requested_at(state, "commitment_request")
    return _on("Sent", asked) if asked else "Not sent"


@dataclass
class RosterRow:
    state: object
    commitment: str
    flagged: bool
    pre_course: str
    post_course: str
    next_label: str = ""
    next_when: object = None
    notes: list = field(default_factory=list)

    @property
    def enrollment(self):
        return self.state.enrollment

    @property
    def person(self):
        return self.state.enrollment.person


def roster(session, now=None) -> list:
    """A row per seat in session, by step then name"""
    now = now or timezone.now()
    states = runner.load(now, session=session)
    flagged = set(
        FormResponse.objects.filter(
            request__session=session, request__kind=Kind.COMMITMENT, flagged=True
        ).values_list("request__enrollment_id", flat=True)
    )
    rows = []
    for state in states:
        row = RosterRow(
            state=state,
            commitment=_commitment_status(state),
            flagged=state.enrollment.pk in flagged,
            pre_course=_form_status(state, Kind.PRE_COURSE),
            post_course=_form_status(state, Kind.POST_COURSE),
            notes=notes(state, person_only=True),
        )
        planned = [
            item for item in schedule.plan(state, now, limit=4) if not item.move
        ][:1]
        if planned:
            row.next_label = touchpoints.BY_KEY[planned[0].what].label
            row.next_when = planned[0].when
        rows.append(row)
    step = lambda row: (  # noqa: E731
        row.enrollment.current_step.phase_id,
        row.enrollment.current_step.order,
        (row.person.get_full_name() or row.person.email).lower(),
    )
    return sorted(rows, key=step)


# Giving seats


def waitlist():
    """Open Boot Camp enrollments with no seat that haven't got past the
    commitment steps: Priority Enrollment - Next Cycle first, then by date
    joined"""
    rows = (
        Enrollment.objects.filter(
            flow__slug=services.FLOW_SLUG,
            ended_at__isnull=True,
            bootcamp_seat__isnull=True,
            current_step__completes_flow=False,
        )
        .exclude(
            current_step__title__in=(services.CONFIRMED_STEP, schedule.ACTIVE_STEP)
        )
        .select_related("person__profile", "current_step", "flow")
    )
    return sorted(
        rows,
        key=lambda e: (
            e.current_step.title != PRIORITY_STEP,
            e.person.date_joined,
            e.pk,
        ),
    )


def give_seats(session, enrollment_ids, actor) -> int:
    """Seat each listed waitlisted enrollment in session; returns how many.
    Their commitment requests follow from the schedule."""
    allowed = {e.pk: e for e in waitlist()}
    seated = 0
    for pk in enrollment_ids:
        enrollment = allowed.get(pk)
        if enrollment is None:
            continue
        services.assign_session(enrollment, session, actor)
        seated += 1
    return seated


# Partner outreach


@dataclass
class PartnerTouchpoint:
    key: str
    label: str
    day: object
    sent: int = 0
    to_go: int = 0
    skipped: Counter = field(default_factory=Counter)

    @property
    def skipped_reasons(self) -> list:
        """[(reason, count)]; templates can't call Counter.items"""
        return sorted(self.skipped.items())


def _partner_state(enrollment, session, sent, key, day, today):
    """("to_go", "") or ("skipped", why) for a partner who hasn't had key for
    session"""
    started = session.partner_outreach_started_at
    start = session.start_date
    if today >= start:
        return "skipped", "the session has started"
    if key == partners.ANNOUNCEMENT:
        if started is not None and enrollment.created_at > started:
            return "skipped", "added after the announcement"
        return "to_go", ""
    reminder = next(r for r in partners.REMINDERS if r.key == key)
    if started is not None and day < _local_day(started):
        return "skipped", "its date passed before outreach was turned on"
    if today > start - timedelta(days=reminder.until):
        return "skipped", "its last day has passed"
    quiet_from = schedule.at(day, time.min) - timedelta(days=partners.QUIET_DAYS)
    if any(m.sent_at >= quiet_from for m in sent):
        return (
            "skipped",
            f"had a partner email in the {partners.QUIET_DAYS} days before",
        )
    return "to_go", ""


def partner_status(session, now=None) -> dict:
    """The partner count, those left out and why, and per touchpoint how many
    were sent, are still to go and were skipped (by reason)"""
    now = now or timezone.now()
    today = timezone.localdate(now)
    recipients = list(partners.recipients())
    sent = partners.sent_to([e.pk for e in recipients])
    days = {partners.ANNOUNCEMENT: None}
    for reminder in partners.REMINDERS:
        days[reminder.key] = session.start_date - timedelta(days=reminder.days_before)
    rows = [
        PartnerTouchpoint(key, touchpoints.BY_KEY[key].label, days[key])
        for key in partners.KEYS
    ]
    counts = dict(
        Message.objects.filter(session=session, touchpoint__in=partners.KEYS)
        .values("touchpoint")
        .annotate(n=Count("pk"))
        .values_list("touchpoint", "n")
    )
    for row in rows:
        row.sent = counts.get(row.key, 0)
        for enrollment in recipients:
            messages = sent.get(enrollment.pk, [])
            if any(
                m.session_id == session.pk and m.touchpoint == row.key for m in messages
            ):
                continue
            state, why = _partner_state(
                enrollment, session, messages, row.key, row.day, today
            )
            if state == "to_go":
                row.to_go += 1
            else:
                row.skipped[why] += 1
    on_step = Enrollment.objects.filter(
        flow__slug=FLOW_SLUGS[Lead.Kind.OUTREACH],
        current_step__title=PARTNER_STEP,
        ended_at__isnull=True,
    )
    left_out = on_step.aggregate(
        opted_out=Count("pk", filter=Q(lead__opted_out_at__isnull=False)),
        bounced=Count(
            "pk",
            filter=Q(
                lead__opted_out_at__isnull=True,
                lead__bounces__gte=settings.BOOTCAMP_PARTNER_MAX_BOUNCES,
            ),
        ),
        no_email=Count(
            "pk",
            filter=Q(
                lead__opted_out_at__isnull=True,
                lead__bounces__lt=settings.BOOTCAMP_PARTNER_MAX_BOUNCES,
                lead__contact_email="",
            ),
        ),
    )
    left_out["not_approved"] = (
        on_step.count() - len(recipients) - sum(left_out.values())
    )
    return {
        "count": len(recipients),
        "left_out": left_out,
        "touchpoints": rows,
        "max_bounces": settings.BOOTCAMP_PARTNER_MAX_BOUNCES,
    }


# Previews


@dataclass
class Preview:
    key: str
    label: str
    audience: str
    copy: object
    subject: str = ""
    html: str = ""
    text: str = ""


def sample_values(session) -> dict:
    """Placeholder values for previews: this session's details, a sample name
    and sample links"""
    values = {
        name: touchpoints.SAMPLE_VALUES.get(name, "")
        for t in touchpoints.TOUCHPOINTS
        for name in t.placeholders
    }
    values.update(applicant_forms.copy_values(session))
    values["first_name"] = SAMPLE_NAME
    values["next_session"] = runner.next_session_text(
        runner.upcoming_sessions(timezone.now()), session
    )
    values["discord_url"] = settings.BOOTCAMP_DISCORD_URL
    values["signup_url"] = absolute_url(reverse("custom_account_signup"))
    if calendar.ready(session):
        values["calendar_link"] = calendar.google_link(session)
    return values


def previews(session) -> list:
    values = sample_values(session)
    copies = {copy.key: copy for copy in EmailTemplate.objects.all()}
    result = []
    for t in touchpoints.TOUCHPOINTS:
        copy = copies.get(t.key)
        preview = Preview(t.key, t.label, t.audience, copy)
        if copy is not None:
            email = render(
                copy.subject,
                copy.body,
                {name: values.get(name, "") for name in t.placeholders},
                partner=t.audience == touchpoints.PARTNER,
                unsubscribe_url=SAMPLE_UNSUBSCRIBE_URL,
            )
            preview.subject, preview.html, preview.text = (
                email.subject,
                email.html,
                email.text,
            )
        result.append(preview)
    return result


# Exports


def _name(person):
    return person.get_full_name() or person.email


def write_responses_csv(out, session, kind):
    """One row per submitted response to session's kind of form, one column
    per question (by its latest wording)"""
    responses = list(
        FormResponse.objects.filter(request__session=session, request__kind=kind)
        .select_related("request__enrollment__person")
        .order_by("submitted_at")
    )
    columns = {}
    for response in responses:
        for item in response.answers:
            columns[item["question_id"]] = item["question_text"]
    writer = csv.writer(out)
    writer.writerow(["Name", "Email", "Submitted", "Flagged", *columns.values()])
    for response in responses:
        person = response.request.enrollment.person
        answers = {
            item["question_id"]: applicant_forms.answer_text(item)
            for item in response.answers
        }
        writer.writerow(
            [
                _name(person),
                person.email,
                timezone.localtime(response.submitted_at).strftime("%Y-%m-%d %H:%M"),
                "yes" if response.flagged else "",
                *(answers.get(question_id, "") for question_id in columns),
            ]
        )


def write_roster_csv(out, session, now=None):
    writer = csv.writer(out)
    writer.writerow(
        [
            "Name",
            "Email",
            "Phone",
            "Step",
            "Status",
            "Commitment",
            "Check commitment",
            "Pre-course survey",
            "Post-course survey",
            "Next email",
            "Next email date",
        ]
    )
    for row in roster(session, now):
        person = row.person
        profile = getattr(person, "profile", None)
        phone = getattr(profile, "phone", "") or ""
        writer.writerow(
            [
                _name(person),
                person.email,
                "" if phone == "None Entered" else phone,
                row.enrollment.current_step.title,
                row.enrollment.get_status_display(),
                row.commitment,
                "yes" if row.flagged else "",
                row.pre_course,
                row.post_course,
                row.next_label,
                timezone.localtime(row.next_when).date().isoformat()
                if row.next_when
                else "",
            ]
        )


# Session update email


def _shown(name, value) -> str:
    if value in (None, ""):
        return "none"
    if name in ("start_date", "end_date"):
        return applicant_forms.long_date(value)
    if name in ("class_start_time", "class_end_time"):
        return f"{_clock(value)} Pacific"
    if name == "class_days":
        return " and ".join(DAY_NAMES[day] + "s" for day in parse_class_days(value))
    if name == "instructor":
        return value.get_full_name() or value.email
    return str(value)


def changes_text(old: dict, new: dict) -> str:
    """'- Start date: Tuesday, … (was …)' lines for each detail that changed"""
    labels = {
        "start_date": "Start date",
        "end_date": "End date",
        "class_days": "Class days",
        "class_start_time": "Classes start",
        "class_end_time": "Classes end",
        "meeting_url": "Zoom link",
        "location_note": "In-person location",
        "instructor": "Instructor",
    }
    lines = []
    for name in DETAIL_FIELDS:
        if old.get(name) != new.get(name):
            lines.append(
                f"- {labels[name]}: {_shown(name, new.get(name))} "
                f"(was {_shown(name, old.get(name))})"
            )
    return "\n".join(lines)


def details(session) -> dict:
    return {name: getattr(session, name) for name in DETAIL_FIELDS}


@dataclass
class UpdateResult:
    sent: int = 0
    skipped: int = 0
    failed: int = 0


def send_update(session, changes: str, actor, now=None) -> UpdateResult:
    """Email everyone confirmed in session what changed, with the calendar
    invite at its next sequence, so calendars update the event. Staff ask for
    it, so the site switch doesn't stop it; the session's switch, pauses and
    the rest of the who-gets-nothing rules do."""
    now = now or timezone.now()
    result = UpdateResult()
    session.invite_sequence += 1
    session.save(update_fields=["invite_sequence"])
    upcoming = runner.upcoming_sessions(now)
    for state in runner.load(now, session=session):
        if not schedule.is_confirmed(state):
            continue
        item = schedule.Due("session_update", session, now, session.invite_sequence)
        if schedule.blocked(state, item):
            result.skipped += 1
            continue
        values = runner._values(state, item, upcoming)
        values["changes"] = changes
        values["calendar_link"] = calendar.google_link(session)
        try:
            message = mail.send(
                state.enrollment,
                "session_update",
                session,
                values,
                key_suffix=session.invite_sequence,
                attachments=[calendar.attachment(session, session.invite_sequence)],
                actor=actor,
                now=now,
            )
        except Exception:
            runner.logger.exception(
                "Session update to enrollment %s failed", state.enrollment.pk
            )
            result.failed += 1
            continue
        if message is None:
            result.skipped += 1
        else:
            result.sent += 1
    return result


def has_submissions(session, kind) -> bool:
    return FormRequest.objects.filter(
        session=session, kind=kind, submitted_at__isnull=False
    ).exists()
