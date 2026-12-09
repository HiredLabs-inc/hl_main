"""The Boot camp emails section of the person panel and person page: what has
been sent, what the schedule sends next, pausing a person's emails, and
sending one now."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from pipeline import mail as pipeline_mail
from pipeline.models import Activity

from . import runner, schedule, services, touchpoints
from .models import BootCampAutomation, Message

# How many planned emails and moves the section lists
NEXT_SHOWN = 3
WAITLIST_KEYS = ("waitlist_welcome", "waitlist_checkin")
# session_update needs the changes, so it's only sent from the session page
NOT_BY_HAND = {"session_update"}


def sendable(session) -> list:
    """Applicant touchpoints staff can send now to someone in session, or on
    the waitlist when session is None"""
    if session is None:
        return list(WAITLIST_KEYS)
    return [
        t.key
        for t in touchpoints.TOUCHPOINTS
        if t.audience == touchpoints.APPLICANT
        and t.key not in WAITLIST_KEYS
        and t.key not in NOT_BY_HAND
    ]


def next_suffix(state, touchpoint, session) -> int:
    """0 if it hasn't been sent for this session, else one past the last"""
    session_id = getattr(session, "pk", None)
    suffixes = [
        suffix
        for (key, sid, suffix) in state.messages
        if key == touchpoint and sid == session_id
    ]
    return max(suffixes) + 1 if suffixes else 0


def notes(state, person_only=False) -> list:
    """Why the schedule won't send them anything, if it won't. person_only
    leaves out the site's and the session's switches and details."""
    enrollment, session = state.enrollment, state.session
    found = []
    if not settings.BOOTCAMP_AUTOMATION_ENABLED and not person_only:
        found.append("Automatic boot camp emails are off on this site.")
    if not pipeline_mail.is_reachable(enrollment.person):
        found.append("They can't be emailed: no address, or do not contact.")
    if state.paused:
        found.append("Emails are paused for them.")
    if enrollment.status in schedule.NO_EMAIL_STATUSES:
        found.append(f"Their status is {enrollment.get_status_display().lower()}.")
    if session is not None and not person_only:
        if session.applicant_emails_missing():
            found.append(
                "Their session needs its "
                + ", ".join(session.applicant_emails_missing())
                + "."
            )
        elif not session.applicant_emails_enabled:
            found.append("Applicant emails are off for their session.")
    return found


def _planned_label(item) -> str:
    if item.move:
        return f"Moves to {item.what}"
    label = touchpoints.BY_KEY[item.what].label
    if item.key_suffix and item.what in schedule.FORM_KIND:
        label += " (reminder)"
    return label


def add_emails(enrollments, now=None):
    """Set on each Boot Camp enrollment: sent_emails (sent, latest
    first), planned ([(label, when)] for the next few emails and moves),
    pause (BootCampAutomation or None), email_notes (why nothing will go)
    and send_choices ([(key, label)] for Send now)."""
    now = now or timezone.now()
    for enrollment in enrollments:
        if not services.is_boot_camp(enrollment):
            continue
        states = runner.load(now, enrollment=enrollment)
        if not states:
            continue
        state = states[0]
        enrollment.sent_emails = list(
            Message.objects.filter(enrollment=enrollment).select_related(
                "sent_by", "session"
            )
        )
        planned = schedule.plan(state, now, limit=NEXT_SHOWN)
        enrollment.planned = [(_planned_label(item), item.when) for item in planned]
        enrollment.pause = runner._one_to_one(state.enrollment, "bootcamp_automation")
        enrollment.email_notes = notes(state)
        planned_keys = {item.what for item in planned if not item.move}
        choices = []
        for key in sendable(state.session):
            label = touchpoints.BY_KEY[key].label
            session = None if key in WAITLIST_KEYS else state.session
            message = state.sent(key, session)
            if message is not None:
                day = timezone.localtime(message.sent_at)
                label += f" (sent {day:%b} {day.day}; sends again)"
            elif key in planned_keys:
                label += " (planned)"
            choices.append((key, label))
        enrollment.send_choices = choices


def send_now(enrollment, touchpoint, actor, now=None):
    """Send one applicant touchpoint now, recorded as sent by actor. A
    touchpoint already sent goes again with the next key suffix. Staff choose
    to send it, so the pause, the session's switch and the site switch don't
    stop it. Raises ValidationError when it can't go; sending errors
    (OSError) are raised."""
    now = now or timezone.now()
    if not services.is_boot_camp(enrollment):
        raise ValidationError("Only Boot Camp enrollments get boot camp emails.")
    states = runner.load(now, enrollment=enrollment)
    if not states:
        raise ValidationError("Only Boot Camp enrollments get boot camp emails.")
    state = states[0]
    if touchpoint not in sendable(state.session):
        known = touchpoints.BY_KEY.get(touchpoint)
        if state.session is None and known and known.audience == touchpoints.APPLICANT:
            raise ValidationError("Give them a session first.")
        raise ValidationError("That email can't be sent from here.")
    session = None if touchpoint in WAITLIST_KEYS else state.session
    if session is not None and session.applicant_emails_missing():
        raise ValidationError(
            "Set the session's "
            + ", ".join(session.applicant_emails_missing())
            + " first."
        )
    item = schedule.Due(
        touchpoint, session, now, next_suffix(state, touchpoint, session)
    )
    message = runner._send(state, item, runner.upcoming_sessions(now), now, actor)
    if message is None:
        raise ValidationError(
            "They can't be emailed: they have no address, or are marked do not contact."
        )
    return message


@transaction.atomic
def set_paused(enrollment, paused: bool, actor, reason: str = ""):
    """Pause or resume a Boot Camp enrollment's emails, recorded on their
    timeline. Resuming runs the schedule for them once it commits."""
    if not services.is_boot_camp(enrollment):
        raise ValidationError("Only Boot Camp enrollments get boot camp emails.")
    automation, _ = BootCampAutomation.objects.select_for_update().get_or_create(
        enrollment=enrollment
    )
    if automation.paused == paused:
        return automation
    reason = reason.strip()[: BootCampAutomation._meta.get_field("reason").max_length]
    automation.paused = paused
    automation.reason = reason if paused else ""
    automation.paused_by = actor if paused else None
    automation.paused_at = timezone.now() if paused else None
    automation.save()
    text = "Paused boot camp emails." if paused else "Resumed boot camp emails."
    if paused and reason:
        text += f" Reason: {reason}"
    Activity.objects.create(
        person=enrollment.person,
        enrollment=enrollment,
        kind=Activity.Kind.NOTE,
        text=text,
        actor=actor,
    )
    if not paused:
        runner.on_commit(enrollment)
    return automation
