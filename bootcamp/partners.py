"""Partner outreach: each session's announcement and two reminders to every
reachable community partner (an Outreach lead on the Partner step), one email
per partner, with the session's flyer attached.

The runner sends them; this module says who gets them and when."""

from dataclasses import dataclass
from datetime import time, timedelta

from django.conf import settings
from django.core import signing
from django.urls import reverse

from hlagents.models import Lead
from hlagents.services import FLOW_SLUGS, PARTNER_STEP
from pipeline.models import Enrollment
from userprofile.signup import absolute_url

from . import touchpoints
from .applicant_forms import copy_values
from .models import Message
from .schedule import at, local_day

ANNOUNCEMENT = "partner_announcement"
UNSUBSCRIBE_SALT = "bootcamp.unsubscribe"
# A reminder is skipped for a partner who had a boot camp partner email in the
# days before it
QUIET_DAYS = 4
FLYER_MIMETYPE = "application/pdf"


@dataclass(frozen=True)
class Reminder:
    key: str
    days_before: int
    # Still sent this many days before S, in case batches held it back
    until: int


REMINDERS = [
    Reminder("partner_reminder_2w", 14, until=8),
    Reminder("partner_reminder_1w", 7, until=1),
]
KEYS = (ANNOUNCEMENT, *(reminder.key for reminder in REMINDERS))


def recipients():
    """Partner enrollments that can be emailed, oldest first"""
    return (
        Enrollment.objects.filter(
            flow__slug=FLOW_SLUGS[Lead.Kind.OUTREACH],
            current_step__title=PARTNER_STEP,
            ended_at__isnull=True,
            status=Enrollment.Status.ACTIVE,
            lead__review_status=Lead.ReviewStatus.APPROVED,
            lead__opted_out_at__isnull=True,
            lead__bounces__lt=settings.BOOTCAMP_PARTNER_MAX_BOUNCES,
        )
        .exclude(lead__contact_email="")
        .select_related("lead")
        .order_by("pk")
    )


def is_reachable(lead) -> bool:
    """The lead's own rules, checked again just before sending"""
    return bool(
        lead is not None
        and lead.contact_email
        and lead.opted_out_at is None
        and lead.review_status == Lead.ReviewStatus.APPROVED
        and lead.bounces < settings.BOOTCAMP_PARTNER_MAX_BOUNCES
    )


def sent_to(enrollment_ids) -> dict:
    """{enrollment id: [Message]} of the partner emails each was sent, from
    any session"""
    sent = {}
    messages = Message.objects.filter(
        enrollment_id__in=enrollment_ids, touchpoint__in=KEYS
    ).order_by("sent_at")
    for message in messages:
        sent.setdefault(message.enrollment_id, []).append(message)
    return sent


def due(enrollment, session, sent, now):
    """The partner touchpoint due to this partner for session now, or None.
    sent is the partner's messages from sent_to.

    The announcement goes to partners who were there when outreach was turned
    on. A reminder goes from its day until `until` days before S, unless its
    day passed before outreach was turned on, or the partner had a partner
    email in the QUIET_DAYS before it."""
    started = session.partner_outreach_started_at
    today = local_day(now)
    start = session.start_date
    if started is None or today >= start:
        return None
    done = {m.touchpoint for m in sent if m.session_id == session.pk}
    if ANNOUNCEMENT not in done and enrollment.created_at <= started:
        return ANNOUNCEMENT
    for reminder in REMINDERS:
        day = start - timedelta(days=reminder.days_before)
        if (
            reminder.key in done
            or day < local_day(started)
            or not day <= today <= start - timedelta(days=reminder.until)
        ):
            continue
        quiet_from = at(day, time.min) - timedelta(days=QUIET_DAYS)
        if any(m.sent_at >= quiet_from for m in sent):
            continue
        return reminder.key
    return None


def values(session) -> dict:
    """Placeholder values for a session's partner emails"""
    allowed = touchpoints.BY_KEY[ANNOUNCEMENT].placeholders
    session_values = copy_values(session)
    result = {name: session_values[name] for name in allowed if name in session_values}
    result["signup_url"] = absolute_url(reverse("custom_account_signup"))
    return result


def flyer(session):
    """The session's flyer as an attachment: (filename, content, mimetype)"""
    with session.flyer.open("rb") as file:
        content = file.read()
    filename = f"{session.start_date.isoformat()} Hired Labs coding boot camp.pdf"
    return (filename, content, FLYER_MIMETYPE)


def unsubscribe_token(lead) -> str:
    return signing.dumps({"l": lead.pk}, salt=UNSUBSCRIBE_SALT)


def unsubscribe_link(lead) -> str:
    return absolute_url(reverse("bootcamp:unsubscribe", args=[unsubscribe_token(lead)]))


def read_unsubscribe_token(token):
    """The Outreach lead a token names, or None. Unsubscribe links don't
    expire."""
    try:
        data = signing.loads(token, salt=UNSUBSCRIBE_SALT)
    except signing.BadSignature:
        return None
    if not isinstance(data, dict):
        return None
    return Lead.objects.filter(pk=data.get("l"), kind=Lead.Kind.OUTREACH).first()
