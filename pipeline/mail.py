"""Emails the site sends to people on its own, recorded on their timeline.
Shared by the boot camp automation (IDEA-012 §3.6) and the nurture flow
(IDEA-006)."""

from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist
from django.core.mail import EmailMultiAlternatives

from .models import Activity

AUTOMATIC = "Automatic: "


def is_reachable(person) -> bool:
    """They have an email address and aren't marked do-not-contact"""
    if person is None or not person.email:
        return False
    try:
        return not person.profile.dnc
    except ObjectDoesNotExist:
        return True


def build(to, subject, text, html="", attachments=(), reply_to=None):
    """An email from DEFAULT_FROM_EMAIL to one address. attachments are
    (filename, content, mimetype) tuples."""
    message = EmailMultiAlternatives(
        subject=subject,
        body=text,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[to],
        reply_to=[reply_to] if reply_to else None,
    )
    if html:
        message.attach_alternative(html, "text/html")
    for filename, content, mimetype in attachments:
        message.attach(filename, content, mimetype)
    return message


def record(subject, actor=None, enrollment=None, person=None, lead=None):
    """An email Activity for a person or a lead. Without an actor it's marked
    as sent by the site."""
    text = subject if actor is not None else AUTOMATIC + subject
    return Activity.objects.create(
        person=person,
        lead=lead,
        enrollment=enrollment,
        kind=Activity.Kind.EMAIL,
        text=text,
        actor=actor,
    )


def send_to_person(
    person,
    subject,
    text,
    html="",
    enrollment=None,
    attachments=(),
    actor=None,
    reply_to=None,
):
    """Email person and record it on their timeline (and the enrollment's).
    Returns the Activity, or None when they can't be emailed (no address, or
    do-not-contact). Sending errors are raised, and nothing is recorded."""
    if not is_reachable(person):
        return None
    build(person.email, subject, text, html, attachments, reply_to).send()
    return record(subject, actor, enrollment, person=person)
