"""IDEA-012 §3.9: the Boot Camp steps the site now does the work of.

- The four confirmation steps (Send Enrollment Confirmation, Send Calendar
  Invite, Send pre-course survey, Send Instructor Intro) become one step,
  Confirmed. Their emails are touchpoints now.
- Send Waitlist 1 and 2 Message are officer Intake emails, out of scope. People
  on them move to Priority Enrollment - Next Cycle.
- People who move keep their step_entered_at, get a step_change Activity, and,
  for the confirmation steps, Message rows for what their old step shows was
  already sent by hand, so it isn't sent again.

Fresh databases only have the placeholder step 0002 gave the flow. It becomes
Send Commitment Form, and the rest of the steps are added, so dev and test
databases have the same steps as prod.
"""

from django.db import migrations

FLOW = "boot-camp"
ONBOARDING = "Boot Camp On-boarding"
WAIT_LIST = "Boot Camp Wait List"
NOTE = "Boot camp automation (IDEA-012)"
HIRED_LABS, PARTICIPANT = "Hired Labs", "Participant"

COMMITMENT = "Send Commitment Form"
FILL_OUT = "Fill out Commitment Form"
CONFIRMED = "Confirmed"
ACTIVE = "Active Student"
PRIORITY = "Priority Enrollment - Next Cycle"

# title -> (owner, description), for steps this migration has to create
NEW_STEPS = {
    COMMITMENT: (
        HIRED_LABS,
        "The site emails the commitment form once they have a seat, then moves "
        "them on. Without a seat they're on the waitlist and stay here.",
    ),
    FILL_OUT: (
        PARTICIPANT,
        "Waiting for their commitment form. Submitting it moves them on; on the "
        "start date the site moves anyone still here to Never Committed.",
    ),
    CONFIRMED: (
        PARTICIPANT,
        "Waiting for the start date. The site sends the confirmation, countdown, "
        "pre-course survey and instructor intro, and moves them to Active "
        "Student on the start date.",
    ),
    ACTIVE: (PARTICIPANT, "Taking the course."),
    PRIORITY: (HIRED_LABS, ""),
    "Never Committed": (
        HIRED_LABS,
        "Didn't return the commitment form by the start date.",
    ),
    "Make Way for Enlisted": (HIRED_LABS, ""),
}
WAIT_LIST_STEPS = [PRIORITY, "Never Committed", "Make Way for Enlisted"]

# Old step -> touchpoints already sent by hand to someone who reached it
CONFIRMATION_STEPS = {
    "Send Enrollment Confirmation": ["commitment_request"],
    "Send Calendar Invite": ["commitment_request", "confirmation"],
    "Send pre-course survey": ["commitment_request", "confirmation"],
    "Send Instructor Intro": [
        "commitment_request",
        "confirmation",
        "pre_course_survey",
    ],
}
WAITLIST_MESSAGE_STEPS = ["Send Waitlist 1 Message", "Send Waitlist 2 Message"]
BACKFILLED = "Sent before automation"


def _find(Step, flow, title):
    return Step.objects.filter(phase__flow_id=flow.pk, title__iexact=title).first()


def _create(Step, phase, title, order):
    owner, description = NEW_STEPS.get(title, (HIRED_LABS, ""))
    return Step.objects.create(
        phase=phase, title=title, owner=owner, description=description, order=order
    )


def _renumber(steps):
    for order, step in enumerate(steps):
        if step.order != order:
            step.order = order
            step.save(update_fields=["order"])


def _move(apps, enrollment, step):
    Enrollment = apps.get_model("pipeline", "Enrollment")
    Activity = apps.get_model("pipeline", "Activity")
    old = enrollment.current_step
    # update(), so step_entered_at and updated_at are kept
    Enrollment.objects.filter(pk=enrollment.pk).update(current_step=step)
    Activity.objects.create(
        person_id=enrollment.person_id,
        lead_id=enrollment.lead_id,
        enrollment=enrollment,
        kind="step_change",
        text=NOTE,
        from_value=old.title[:200],
        to_value=step.title,
    )


def _onboarding_phase(apps, flow):
    """The On-boarding phase, holding Send Commitment Form"""
    Phase = apps.get_model("pipeline", "Phase")
    Step = apps.get_model("pipeline", "Step")
    commitment = _find(Step, flow, COMMITMENT)
    if commitment is not None:
        return commitment.phase
    placeholder = Step.objects.filter(phase__flow_id=flow.pk, title=flow.name).first()
    if placeholder is not None:
        placeholder.title = COMMITMENT
        placeholder.owner, placeholder.description = NEW_STEPS[COMMITMENT]
        placeholder.save(update_fields=["title", "owner", "description"])
        phase = placeholder.phase
        if phase.title == flow.name:
            phase.title = ONBOARDING
            phase.save(update_fields=["title"])
        return phase
    phase = Phase.objects.filter(flow_id=flow.pk).order_by("order", "id").first()
    if phase is None:
        phase = Phase.objects.create(flow_id=flow.pk, title=ONBOARDING, order=0)
    _create(Step, phase, COMMITMENT, -1)
    return phase


def _add_onboarding_steps(apps, flow, phase):
    """Make sure On-boarding has Fill out Commitment Form, Confirmed and Active
    Student, in that order after Send Commitment Form"""
    Step = apps.get_model("pipeline", "Step")
    removed = {t.lower() for t in [*CONFIRMATION_STEPS, *WAITLIST_MESSAGE_STEPS]}
    steps = [
        step
        for step in phase.steps.order_by("order", "id")
        if step.title.lower() not in removed
    ]
    titles = [step.title.lower() for step in steps]

    def insert_after(title, after):
        if _find(Step, flow, title) is not None:
            return
        position = (
            titles.index(after.lower()) + 1 if after.lower() in titles else len(steps)
        )
        step = _create(Step, phase, title, 0)
        steps.insert(position, step)
        titles.insert(position, title.lower())

    insert_after(FILL_OUT, COMMITMENT)
    insert_after(CONFIRMED, FILL_OUT)
    insert_after(ACTIVE, CONFIRMED)
    _renumber(steps)
    return _find(Step, flow, CONFIRMED)


def _add_wait_list(apps, flow, onboarding):
    Phase = apps.get_model("pipeline", "Phase")
    Step = apps.get_model("pipeline", "Step")
    phase = Phase.objects.filter(flow_id=flow.pk, title=WAIT_LIST).first()
    if phase is None:
        order = onboarding.order + 1
        for later in Phase.objects.filter(flow_id=flow.pk, order__gte=order):
            later.order += 1
            later.save(update_fields=["order"])
        phase = Phase.objects.create(flow_id=flow.pk, title=WAIT_LIST, order=order)
    for title in WAIT_LIST_STEPS:
        if _find(Step, flow, title) is None:
            _create(Step, phase, title, phase.steps.count())
    return _find(Step, flow, PRIORITY)


def forwards(apps, schema_editor):
    Flow = apps.get_model("pipeline", "Flow")
    Step = apps.get_model("pipeline", "Step")
    Enrollment = apps.get_model("pipeline", "Enrollment")
    Seat = apps.get_model("bootcamp", "BootCampSeat")
    Message = apps.get_model("bootcamp", "Message")
    flow = Flow.objects.filter(slug=FLOW).first()
    if flow is None:
        return
    onboarding = _onboarding_phase(apps, flow)
    confirmed = _add_onboarding_steps(apps, flow, onboarding)
    priority = _add_wait_list(apps, flow, onboarding)

    moves = [(title, priority, []) for title in WAITLIST_MESSAGE_STEPS] + [
        (title, confirmed, sent) for title, sent in CONFIRMATION_STEPS.items()
    ]
    for title, target, sent in moves:
        old = _find(Step, flow, title)
        if old is None:
            continue
        for enrollment in Enrollment.objects.filter(current_step=old).select_related(
            "current_step"
        ):
            _move(apps, enrollment, target)
            seat = Seat.objects.filter(enrollment=enrollment).first()
            for touchpoint in sent:
                Message.objects.get_or_create(
                    enrollment=enrollment,
                    touchpoint=touchpoint,
                    session_id=seat.session_id if seat else None,
                    key_suffix=0,
                    defaults={
                        "subject": BACKFILLED,
                        "sent_at": enrollment.step_entered_at,
                    },
                )
        if Enrollment.objects.filter(current_step=old).exists():
            raise RuntimeError(
                f"Enrollments are still on the removed step {old.title}; "
                "move them before migrating."
            )
        old.delete()


def backwards(apps, schema_editor):
    """Put the removed steps back. Everyone on Confirmed goes back to Send
    Enrollment Confirmation, and the back-filled messages are deleted."""
    Flow = apps.get_model("pipeline", "Flow")
    Step = apps.get_model("pipeline", "Step")
    Enrollment = apps.get_model("pipeline", "Enrollment")
    Message = apps.get_model("bootcamp", "Message")
    flow = Flow.objects.filter(slug=FLOW).first()
    if flow is None:
        return
    commitment = _find(Step, flow, COMMITMENT)
    confirmed = _find(Step, flow, CONFIRMED)
    if commitment is None or confirmed is None:
        return
    phase = commitment.phase
    steps = list(phase.steps.order_by("order", "id"))
    position = steps.index(commitment) + 1
    for title in WAITLIST_MESSAGE_STEPS:
        steps.insert(position, _create(Step, phase, title, 0))
        position += 1
    position = steps.index(confirmed)
    restored = []
    for title in CONFIRMATION_STEPS:
        step = _create(Step, phase, title, 0)
        restored.append(step)
        steps.insert(position, step)
        position += 1
    steps.remove(confirmed)
    _renumber(steps)
    for enrollment in Enrollment.objects.filter(current_step=confirmed).select_related(
        "current_step"
    ):
        _move(apps, enrollment, restored[0])
    Message.objects.filter(subject=BACKFILLED).delete()
    confirmed.delete()


class Migration(migrations.Migration):
    dependencies = [
        ("bootcamp", "0002_session_details_and_automation"),
        ("pipeline", "0008_intake_formerly_incarcerated_step"),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
