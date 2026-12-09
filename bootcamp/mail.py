"""Sending one boot camp email: claim it, render its copy into the layout,
send it and record it on the person's or the partner lead's timeline."""

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from pipeline import mail as pipeline_mail

from . import partners, touchpoints
from .models import EmailTemplate, Message
from .rendering import render


class MissingCopy(Exception):
    pass


def copy_for(touchpoint: str) -> EmailTemplate:
    copy = EmailTemplate.objects.filter(key=touchpoint).first()
    if copy is None:
        raise MissingCopy(
            f'There\'s no email copy for "{touchpoints.BY_KEY[touchpoint].label}". '
            "Add it in admin."
        )
    return copy


def send(
    enrollment,
    touchpoint: str,
    session,
    values: dict,
    key_suffix: int = 0,
    attachments=(),
    subject_prefix: str = "",
    actor=None,
    now=None,
):
    """Send touchpoint's email to the enrollment's person, or its partner lead,
    once. Returns the Message, or None if it was already sent or they can't be
    emailed.

    The Message row is claimed and committed before sending, so a second
    runner finds it and stops. If sending fails, the row is deleted, so the
    next run tries again, and the error is raised."""
    copy = copy_for(touchpoint)
    with transaction.atomic():
        message, created = Message.objects.get_or_create(
            enrollment=enrollment,
            touchpoint=touchpoint,
            session=session,
            key_suffix=key_suffix,
            defaults={"sent_by": actor},
        )
    if not created:
        return None
    try:
        lead = enrollment.lead if enrollment.lead_id else None
        email = render(
            subject_prefix + copy.subject,
            copy.body,
            values,
            partner=lead is not None,
            unsubscribe_url=partners.unsubscribe_link(lead) if lead else "",
        )
        if lead is not None:
            activity = _send_to_lead(enrollment, email, attachments, actor)
        else:
            activity = pipeline_mail.send_to_person(
                enrollment.person,
                email.subject,
                email.text,
                email.html,
                enrollment=enrollment,
                attachments=attachments,
                actor=actor,
                reply_to=settings.BOOTCAMP_REPLY_TO,
            )
    except BaseException:
        message.delete()
        raise
    if activity is None:
        message.delete()
        return None
    message.subject = email.subject[: Message._meta.get_field("subject").max_length]
    message.sent_at = now or timezone.now()
    message.save(update_fields=["subject", "sent_at"])
    return message


def _send_to_lead(enrollment, email, attachments, actor):
    """Email a partner lead and record it on its timeline, or None when it
    can't be emailed"""
    lead = enrollment.lead
    if not partners.is_reachable(lead):
        return None
    pipeline_mail.build(
        lead.contact_email,
        email.subject,
        email.text,
        email.html,
        attachments,
        settings.BOOTCAMP_REPLY_TO,
    ).send()
    return pipeline_mail.record(email.subject, actor, enrollment, lead=lead)
