"""Boot Camp enrollments and the sessions they're placed in.

An enrollment without a session is on the waitlist.
"""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from pipeline import services
from pipeline.models import Activity, Enrollment, Step

from .models import BootCampSeat, BootCampSession, FormRequest, FormTemplate

FLOW_SLUG = "boot-camp"
WAITLIST = "Waitlist"
# Where a seat moves people: to get the commitment form, or
# straight to Confirmed if they've already committed to that session
COMMITMENT_STEP = "Send Commitment Form"
# Where emailing the commitment form moves them, to wait for their answers
AWAITING_STEP = "Fill out Commitment Form"
CONFIRMED_STEP = "Confirmed"


def is_boot_camp(enrollment: Enrollment) -> bool:
    return enrollment.flow.slug == FLOW_SLUG


def add_sessions(enrollments):
    """Set session, session_choices and past_sessions on each enrollment."""
    enrollments = [enrollment for enrollment in enrollments if is_boot_camp(enrollment)]
    if not enrollments:
        return
    seats = BootCampSeat.objects.filter(enrollment__in=enrollments).select_related(
        "session"
    )
    sessions = {seat.enrollment_id: seat.session for seat in seats}
    today = timezone.localdate()
    every = list(BootCampSession.objects.all())
    upcoming = [session for session in every if session.start_date >= today]
    past = [session for session in reversed(every) if session.start_date < today]
    for enrollment in enrollments:
        enrollment.session = sessions.get(enrollment.pk)
        enrollment.session_choices = upcoming
        enrollment.past_sessions = past


def has_started(enrollment: Enrollment) -> bool:
    """They have a seat in a session that has started."""
    if hasattr(enrollment, "session"):
        session = enrollment.session
    else:
        seat = (
            BootCampSeat.objects.filter(enrollment=enrollment)
            .select_related("session")
            .first()
        )
        session = seat.session if seat else None
    return session is not None and session.start_date <= timezone.localdate()


def status_rule(enrollment: Enrollment, refusals):
    """Add the Boot Camp ending rules to refusals, by whether it started."""
    if not is_boot_camp(enrollment):
        return
    completed, withdrawn, dropped = (
        Enrollment.Status.COMPLETED,
        Enrollment.Status.WITHDRAWN,
        Enrollment.Status.DROPPED,
    )
    if has_started(enrollment):
        refusals[withdrawn] = "Their session has started; drop them instead."
        refusals[dropped] = ""
    else:
        refusals[dropped] = (
            "Only students whose session has started can be dropped; withdraw "
            "them instead."
        )
        refusals[completed] = (
            refusals[completed] or "Give them a session that has started first."
        )


def has_committed(enrollment: Enrollment, session) -> bool:
    """Whether they submitted the commitment form for this session."""
    return FormRequest.objects.filter(
        enrollment=enrollment,
        session=session,
        kind=FormTemplate.Kind.COMMITMENT,
        submitted_at__isnull=False,
    ).exists()


def _seat_step(enrollment, session):
    """The step a seat in session moves this enrollment to, or None."""
    title = CONFIRMED_STEP if has_committed(enrollment, session) else COMMITMENT_STEP
    steps = {
        step.title: step
        for step in Step.objects.filter(
            phase__flow=enrollment.flow, title__in=(title, CONFIRMED_STEP)
        )
    }
    target, confirmed = steps.get(title), steps.get(CONFIRMED_STEP)
    current = enrollment.current_step
    if target is None or current.completes_flow:
        return None
    if (
        confirmed is not None
        and current.phase_id == confirmed.phase_id
        and (current.order, current.pk) >= (confirmed.order, confirmed.pk)
    ):
        return None
    return None if current.pk == target.pk else target


@transaction.atomic
def assign_session(enrollment: Enrollment, session, actor):
    """Give an enrollment a seat in session, or the waitlist when it's None.

    A seat moves an open enrollment to Send Commitment Form, or Confirmed if they
    committed to that session. Ended enrollments can get a session too.

    Returns:
        The step they moved to, or None.
    """
    enrollment = (
        Enrollment.objects.select_for_update(of=("self",))
        .select_related("flow")
        .get(pk=enrollment.pk)
    )
    if not is_boot_camp(enrollment):
        raise ValidationError("Only Boot Camp enrollments have sessions.")
    seat = (
        BootCampSeat.objects.filter(enrollment=enrollment)
        .select_related("session")
        .first()
    )
    old = seat.session if seat else None
    if old == session:
        return None
    if session is None:
        seat.delete()
    elif seat is None:
        BootCampSeat.objects.create(enrollment=enrollment, session=session)
    else:
        seat.session = session
        seat.save(update_fields=["session"])
    Activity.objects.create(
        person=enrollment.person,
        enrollment=enrollment,
        kind=Activity.Kind.SESSION_CHANGE,
        from_value=old.label if old else WAITLIST,
        to_value=session.label if session else WAITLIST,
        actor=actor,
    )
    step = (
        _seat_step(enrollment, session) if session and not enrollment.is_ended else None
    )
    if step is not None:
        services.move_to_step(enrollment, step, actor)
    from . import runner

    runner.on_commit(enrollment)
    return step
