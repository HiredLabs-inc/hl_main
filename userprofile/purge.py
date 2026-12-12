"""Legacy accounts the old signup flow created before an email was verified."""

from allauth.account.adapter import get_adapter
from django.contrib.auth.hashers import UNUSABLE_PASSWORD_PREFIX
from django.contrib.auth.models import User
from django.contrib.sites.shortcuts import get_current_site
from django.db.models import Q

from .guards import VOLUNTEERS_GROUP
from .models import PendingSignup
from .signup import signup_link


def legacy_unverified_users(before):
    """Non-staff, non-volunteer users joined before `before` who never got going.

    That is, no password, no verified email, no onboarding and no Participant.
    """
    return (
        User.objects.filter(is_staff=False, is_superuser=False, date_joined__lt=before)
        .exclude(groups__name=VOLUNTEERS_GROUP)
        .filter(Q(password="") | Q(password__startswith=UNUSABLE_PASSWORD_PREFIX))
        .exclude(emailaddress__verified=True)
        .exclude(profile__is_onboarded=True)
        .exclude(participant__isnull=False)
        .distinct()
        .order_by("date_joined")
    )


def invite_and_delete(user):
    """Email a new signup link, then delete the account; keep it if sending fails."""
    email = user.email.strip().lower()
    if not email:
        user.delete()  # nobody to invite
        return
    PendingSignup.objects.filter(email=email).delete()
    pending = PendingSignup.objects.create(email=email)
    context = {
        "email": email,
        "signup_url": signup_link(pending),
        "current_site": get_current_site(None),
    }
    try:
        get_adapter().send_mail("account/email/signup_invite", email, context)
    except Exception:
        pending.delete()
        raise
    user.delete()
