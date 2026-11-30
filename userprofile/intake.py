"""Where new signups enter the pipeline: the Intake flow. Each verification step
applies only to people with that status (Step.applies_to, IDEA-011 §3.3). A
person enters at the first step that applies to them and moves step by step,
skipping the steps that don't apply, until Triage."""

import logging

from django.db import transaction

from pipeline import services
from pipeline.models import Enrollment, Flow

from .models import Profile

INTAKE_SLUG = "intake"
# Service flows a person can opt in to at signup, by Profile field
SERVICE_FLOWS = (
    ("wants_resume_job_search", "resume-job-search"),
    ("wants_boot_camp", "boot-camp"),
)
VETERAN = "veteran"
FORMERLY_INCARCERATED = "formerly_incarcerated"
# The profile flag each verification sets once a reviewer has checked it
VERIFIED_FLAG = {
    VETERAN: "veteran_verified",
    FORMERLY_INCARCERATED: "formerly_incarcerated_verified",
}

logger = logging.getLogger(__name__)


def _applies(profile, step):
    """Whether a step is for this person. Blank applies_to means everyone."""
    key = step.applies_to
    if not key:
        return True
    if key == VETERAN:
        return profile.is_veteran is not False
    if key == FORMERLY_INCARCERATED:
        return profile.is_formerly_incarcerated
    # An unknown key is a configuration error. Keep the person in the step, so
    # staff see it, rather than skipping a check silently.
    logger.warning("Step %s has unknown applies_to %r", step.pk, key)
    return True


def next_applicable_step(step, profile):
    """The step after `step` that applies to this person, or None if there is none"""
    following = step.next_step()
    while following is not None and not _applies(profile, following):
        following = following.next_step()
    return following


def enroll_services(profile, actor):
    """Enroll the person in each service they opted into and aren't in yet.
    Called once every verification that applies to them has passed, and when a
    service is added after that. Returns the new enrollments."""
    created = []
    for field, slug in SERVICE_FLOWS:
        if not getattr(profile, field):
            continue
        flow = Flow.objects.filter(slug=slug).first()
        if flow is None:
            logger.error("No %s flow; %s was not enrolled", slug, profile.user_id)
            continue
        try:
            created.append(services.enroll(profile.user, flow, actor=actor))
        except services.AlreadyEnrolled:
            pass
    return created


def awaiting_any_verification(user):
    """Whether the person is in Intake on a verification step (not yet past them)"""
    return (
        Enrollment.objects.filter(
            person=user, flow__slug=INTAKE_SLUG, ended_at__isnull=True
        )
        .exclude(current_step__applies_to="")
        .exclude(current_step__applies_to__isnull=True)
        .exists()
    )


def start_intake(user, profile=None):
    """Enroll user in Intake unless they're already in any flow (onboarding can
    run more than once, BUG-003). Starts at the first step that applies to them.
    Returns the new enrollment or None."""
    if Enrollment.objects.filter(person=user).exists():
        return None
    try:
        intake = Flow.objects.get(slug=INTAKE_SLUG)
    except Flow.DoesNotExist:
        # Never block a signup; staff can enroll them by hand
        logger.error("No Intake flow; user %s was not enrolled", user.pk)
        return None
    if profile is None:
        profile = Profile.objects.filter(user=user).first()
    step = intake.first_step()
    if profile is not None:
        while step is not None and not _applies(profile, step):
            step = step.next_step()
    try:
        enrollment = services.enroll(user, intake, actor=user, step=step)
    except services.AlreadyEnrolled:
        return None
    if profile is not None and step is not None and not step.applies_to:
        enroll_services(profile, actor=user)
    return enrollment


def awaiting_verification(user, kind):
    """The person's open Intake enrollment if it's on the verification step for
    `kind` (VETERAN or FORMERLY_INCARCERATED), else None"""
    return (
        Enrollment.objects.filter(
            person=user,
            flow__slug=INTAKE_SLUG,
            ended_at__isnull=True,
            current_step__applies_to=kind,
        )
        .select_related("current_step__phase")
        .first()
    )


@transaction.atomic
def verify_and_advance(profile, actor, kind):
    """Mark the status verified and move their Intake enrollment to the next step
    that applies (eventually Triage). Returns the enrollment, or None if they
    weren't awaiting this check."""
    enrollment = awaiting_verification(profile.user, kind)
    if enrollment is None:
        return None
    next_step = next_applicable_step(enrollment.current_step, profile)
    if next_step is None:
        return None
    setattr(profile, VERIFIED_FLAG[kind], True)
    profile.save(update_fields=[VERIFIED_FLAG[kind], "updated_at"])
    enrollment = services.move_to_step(enrollment, next_step, actor)
    if not next_step.applies_to:
        # Past the last verification: the service flows the person opted into
        enroll_services(profile, actor)
    return enrollment
