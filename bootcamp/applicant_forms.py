"""Forms Boot Camp applicants fill in from an emailed link, without logging in:
the commitment form and the pre- and post-course surveys.

A FormRequest is one form for one enrollment and session. Its link carries a
signed token naming the request, accepted for 60 days. A form is submitted
once; staff can reopen it for one more submission. Submitting the commitment
form confirms the person, whatever they answered: answers that aren't the
expected ones flag it for staff to check, and never block it."""

from datetime import date, timedelta

from django.conf import settings
from django.core import signing
from django.core.exceptions import ValidationError
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from pipeline import mail as pipeline_mail
from pipeline import services as pipeline_services
from pipeline.models import Activity, Enrollment, Step
from userprofile.signup import absolute_url

from . import services, touchpoints
from .models import (
    BootCampSeat,
    EmailTemplate,
    FormRequest,
    FormResponse,
    FormTemplate,
    _clock,
)
from .rendering import render

TOKEN_SALT = "bootcamp.form"
LINK_MAX_AGE = timedelta(days=60)
Kind = FormTemplate.Kind
# The touchpoint whose copy carries each form's link. Emailing a link from the
# person panel uses it.
LINK_TOUCHPOINT = {
    Kind.COMMITMENT: "commitment_request",
    Kind.PRE_COURSE: "pre_course_survey",
    Kind.POST_COURSE: "post_course_survey",
}
AWAITING_STEP = services.AWAITING_STEP


class AlreadySubmitted(Exception):
    pass


def make_token(form_request) -> str:
    return signing.dumps({"r": form_request.pk}, salt=TOKEN_SALT)


def read_token(token):
    """(form_request, expired) for a good token, or (None, False). An expired
    token still names its request, so the page can say it has expired."""
    try:
        payload, expired = (
            signing.loads(token, salt=TOKEN_SALT, max_age=LINK_MAX_AGE),
            False,
        )
    except signing.SignatureExpired:
        payload, expired = signing.loads(token, salt=TOKEN_SALT), True
    except signing.BadSignature:
        return None, False
    if not isinstance(payload, dict) or not isinstance(payload.get("r"), int):
        return None, False
    form_request = (
        FormRequest.objects.select_related(
            "enrollment__person", "enrollment__flow", "session", "template"
        )
        .filter(pk=payload["r"])
        .first()
    )
    return form_request, expired and form_request is not None


def form_link(form_request, request=None) -> str:
    return absolute_url(
        reverse("bootcamp:form", args=[make_token(form_request)]), request
    )


def long_date(value: date) -> str:
    """Tuesday, January 12, 2027"""
    return f"{value:%A}, {value:%B} {value.day}, {value.year}" if value else ""


def copy_values(session, person=None) -> dict:
    """Placeholder values for a person and their session, for email copy and
    form questions"""
    instructor = session.instructor
    return {
        "first_name": person.first_name if person else "",
        "start_date": long_date(session.start_date),
        "end_date": long_date(session.end_date),
        "schedule": session.schedule_text,
        "start_time": f"{_clock(session.class_start_time)} Pacific"
        if session.class_start_time
        else "",
        "meeting_url": session.meeting_url,
        "location_note": session.location_note,
        "instructor_name": (instructor.get_full_name() or instructor.email)
        if instructor
        else "",
    }


def seat_session(enrollment):
    seat = (
        BootCampSeat.objects.filter(enrollment=enrollment)
        .select_related("session")
        .first()
    )
    return seat.session if seat else None


def request_form(enrollment: Enrollment, kind: str, session=None) -> FormRequest:
    """The enrollment's request for this kind of form in session (their seat's
    session by default), made with the active template if there isn't one yet"""
    if not services.is_boot_camp(enrollment):
        raise ValidationError("Only Boot Camp enrollments get boot camp forms.")
    if kind not in Kind.values:
        raise ValidationError("Unknown form.")
    session = session or seat_session(enrollment)
    if session is None:
        raise ValidationError("Give them a session first.")
    existing = FormRequest.objects.filter(
        enrollment=enrollment, kind=kind, session=session
    ).first()
    if existing:
        return existing
    template = FormTemplate.objects.filter(kind=kind, active=True).first()
    if template is None:
        raise ValidationError(
            f"There's no active {Kind(kind).label.lower()}. Make one active in admin."
        )
    form_request, _ = FormRequest.objects.get_or_create(
        enrollment=enrollment,
        kind=kind,
        session=session,
        defaults={"template": template},
    )
    return form_request


def add_form_requests(enrollments):
    """Set form_requests (each with its link, flag and answers) and
    requestable_kinds (kinds with no request for their session yet) on each
    Boot Camp enrollment. Uses
    the session from bootcamp.services.add_sessions."""
    enrollments = [e for e in enrollments if services.is_boot_camp(e)]
    if not enrollments:
        return
    requests = FormRequest.objects.filter(enrollment__in=enrollments).select_related(
        "session", "template", "response"
    )
    by_enrollment = {}
    for form_request in requests:
        form_request.link = form_link(form_request)
        response = getattr(form_request, "response", None)
        form_request.flagged = bool(response and response.flagged)
        form_request.answer_rows = (
            [(item["question_text"], answer_text(item)) for item in response.answers]
            if form_request.is_submitted and response
            else []
        )
        by_enrollment.setdefault(form_request.enrollment_id, []).append(form_request)
    for enrollment in enrollments:
        if not hasattr(enrollment, "session"):
            enrollment.session = seat_session(enrollment)
        enrollment.form_requests = by_enrollment.get(enrollment.pk, [])
        taken = {
            r.kind
            for r in enrollment.form_requests
            if r.session_id == getattr(enrollment.session, "pk", None)
        }
        # Ended enrollments are only due the post-course survey
        kinds = (
            Kind.choices
            if not enrollment.is_ended
            else [(Kind.POST_COURSE, Kind.POST_COURSE.label)]
        )
        enrollment.requestable_kinds = (
            [(kind, label) for kind, label in kinds if kind not in taken]
            if enrollment.session
            else []
        )


def answer_text(item) -> str:
    """One saved answer as text: "Yes", "Other: I travel in March", "A, B" """
    answer = item.get("answer")
    if isinstance(answer, list):
        answer = ", ".join(str(part) for part in answer)
    if answer in ("", None):
        return "(no answer)"
    answer = str(answer)
    if item.get("other_text"):
        answer = answer.replace("Other", f"Other: {item['other_text']}", 1)
    return answer


def summary(form_request, answers, flagged) -> str:
    """The answers as text, for the person's timeline"""
    lines = []
    if flagged:
        check = (
            "Check commitment"
            if form_request.kind == Kind.COMMITMENT
            else "Check answers"
        )
        lines += [f"{check}: an answer wasn't the expected one.", ""]
    for number, item in enumerate(answers, start=1):
        lines += [f"{number}. {item['question_text']}", answer_text(item), ""]
    return "\n".join(lines).strip()


@transaction.atomic
def submit(form_request: FormRequest, answers: list, flagged: bool) -> FormResponse:
    """Save the answers, record them on the person's timeline and, for the
    commitment form, confirm them (move them to Confirmed). Raises
    AlreadySubmitted if it has been submitted since the form was opened."""
    form_request = (
        FormRequest.objects.select_for_update(of=("self",))
        .select_related("enrollment__flow", "enrollment__person", "session")
        .get(pk=form_request.pk)
    )
    if form_request.is_submitted:
        raise AlreadySubmitted
    now = timezone.now()
    response = FormResponse.objects.create(
        request=form_request, answers=answers, flagged=flagged, submitted_at=now
    )
    form_request.submitted_at = now
    form_request.save(update_fields=["submitted_at"])
    enrollment = form_request.enrollment
    Activity.objects.create(
        person=enrollment.person,
        enrollment=enrollment,
        kind=Activity.Kind.FORM,
        to_value=f"{form_request.get_kind_display()} submitted",
        text=summary(form_request, answers, flagged),
    )
    if form_request.kind == Kind.COMMITMENT:
        _confirm(enrollment, form_request.session)
    from . import runner

    runner.on_commit(enrollment)
    return response


def _confirm(enrollment, session):
    """Move them to Confirmed if they still have a seat in session"""
    if enrollment.is_ended or seat_session(enrollment) != session:
        return
    step = services._seat_step(enrollment, session)
    if step is not None:
        pipeline_services.move_to_step(enrollment, step, None)


@transaction.atomic
def reopen(form_request: FormRequest, actor) -> FormRequest:
    """Let them submit again. Their earlier answers stay on the timeline."""
    form_request = FormRequest.objects.select_for_update(of=("self",)).get(
        pk=form_request.pk
    )
    if not form_request.is_submitted:
        raise ValidationError("It hasn't been submitted, so it's already open.")
    FormResponse.objects.filter(request=form_request).delete()
    form_request.submitted_at = None
    form_request.save(update_fields=["submitted_at"])
    Activity.objects.create(
        person=form_request.enrollment.person,
        enrollment=form_request.enrollment,
        kind=Activity.Kind.FORM,
        to_value=f"{form_request.get_kind_display()} reopened",
        text="They can submit it once more. Their earlier answers are in the "
        "timeline entry for that submission.",
        actor=actor,
    )
    return form_request


@transaction.atomic
def clear_flag(form_request: FormRequest, actor) -> FormRequest:
    """Staff have checked flagged answers; the answers stay as they are"""
    response = (
        FormResponse.objects.select_for_update()
        .filter(request=form_request, flagged=True)
        .first()
    )
    if response is None:
        raise ValidationError("There's nothing to check on this form.")
    response.flagged = False
    response.save(update_fields=["flagged"])
    Activity.objects.create(
        person=form_request.enrollment.person,
        enrollment=form_request.enrollment,
        kind=Activity.Kind.FORM,
        to_value=f"{form_request.get_kind_display()} checked",
        text="The answers were checked and the flag cleared.",
        actor=actor,
    )
    return form_request


def send_link(form_request: FormRequest, actor, request=None):
    """Email the form's link with its touchpoint's copy, recorded on their
    timeline as sent by actor. Emailing the commitment form moves someone on
    Send Commitment Form to Fill out Commitment Form. Sending errors (OSError)
    are raised, and nothing is recorded."""
    if form_request.is_submitted:
        raise ValidationError("They've already submitted it. Reopen it first.")
    key = LINK_TOUCHPOINT[form_request.kind]
    copy = EmailTemplate.objects.filter(key=key).first()
    if copy is None:
        raise ValidationError(
            f'There\'s no email copy for "{touchpoints.BY_KEY[key].label}" yet. '
            "Add it in admin."
        )
    enrollment = form_request.enrollment
    person = enrollment.person
    values = {
        **copy_values(form_request.session, person),
        "form_link": form_link(form_request, request),
    }
    email = render(copy.subject, copy.body, values)
    activity = pipeline_mail.send_to_person(
        person,
        email.subject,
        email.text,
        email.html,
        enrollment=enrollment,
        actor=actor,
        reply_to=settings.BOOTCAMP_REPLY_TO,
    )
    if activity is None:
        raise ValidationError(
            "They can't be emailed: they have no address, or are marked do not contact."
        )
    form_request.sent_at = timezone.now()
    form_request.save(update_fields=["sent_at"])
    if form_request.kind == Kind.COMMITMENT:
        mark_sent(enrollment, actor)
    return activity


def mark_sent(enrollment, actor):
    """Move them from Send Commitment Form to Fill out Commitment Form, now
    the form has been emailed"""
    enrollment.refresh_from_db()
    if enrollment.is_ended or enrollment.current_step.title != services.COMMITMENT_STEP:
        return
    step = Step.objects.filter(
        phase__flow=enrollment.flow_id, title=AWAITING_STEP
    ).first()
    if step is not None:
        pipeline_services.move_to_step(enrollment, step, actor)
