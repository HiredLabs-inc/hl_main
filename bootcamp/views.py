"""The form pages applicants open from an emailed link, and the staff actions
behind the Forms section of the person panel and person page."""

import contextlib
import json
import logging

import markdown
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.safestring import mark_safe
from django.views.decorators.http import require_POST

from hlagents import services as hlagents_services
from pipeline.models import Enrollment
from userprofile.guards import staff_required

from . import applicant_forms, panel, partners, services
from .forms import ResponseForm
from .models import FormRequest, FormTemplate
from .rendering import fill

logger = logging.getLogger(__name__)


def unsubscribe_view(request, token):
    """A partner stops getting boot camp emails. No login: the token is the
    key. GET only asks, so link scanners in mail systems don't unsubscribe
    anyone."""
    lead = partners.read_unsubscribe_token(token)
    context = {"title": "Unsubscribe"}
    if lead is None:
        return render(request, "bootcamp/unsubscribe_invalid.html", context, status=404)
    if request.method == "POST":
        hlagents_services.set_opted_out(lead, True, actor=None)
    context.update(lead=lead, done=lead.opted_out_at is not None)
    return render(request, "bootcamp/unsubscribe.html", context)


def form_view(request, token):
    """The form a link's token names. No login: the token is the key."""
    form_request, expired = applicant_forms.read_token(token)
    if form_request is None or expired:
        return render(
            request,
            "bootcamp/form_link_invalid.html",
            {"expired": expired},
            status=410 if expired else 404,
        )
    enrollment, session = form_request.enrollment, form_request.session
    context = {"form_request": form_request, "title": form_request.template.title}
    if form_request.is_submitted:
        return render(request, "bootcamp/form_thanks.html", context)
    if (
        form_request.kind == FormTemplate.Kind.COMMITMENT
        and applicant_forms.seat_session(enrollment) != session
    ):
        return render(request, "bootcamp/form_moved.html", context)
    values = applicant_forms.copy_values(session, enrollment.person)
    form = ResponseForm(
        form_request.template.questions.all(),
        values,
        data=request.POST if request.method == "POST" else None,
    )
    if request.method == "POST" and form.is_valid():
        answers = form.answers()
        # Submitted in another tab since: the redirect shows the thanks page
        with contextlib.suppress(applicant_forms.AlreadySubmitted):
            applicant_forms.submit(form_request, answers, form.flagged(answers))
        return redirect(request.path)
    context.update(
        title=fill(form_request.template.title, values),
        intro=mark_safe(
            markdown.markdown(fill(form_request.template.intro, values, escape=True))
        ),
        form=form,
    )
    return render(request, "bootcamp/form.html", context)


def _toast(response, text, category="success"):
    events = {"toast": {"category": category, "text": text}}
    if category == "success":
        # The dashboard refreshes: emailing the commitment form can move a step
        events["enrollment-changed"] = True
    response["HX-Trigger"] = json.dumps(events)
    return response


def _section(request, enrollment, text=None, error=None):
    """The enrollment's Forms section, with a toast"""
    services.add_sessions([enrollment])
    applicant_forms.add_form_requests([enrollment])
    response = render(
        request, "bootcamp/partials/forms_section.html", {"enrollment": enrollment}
    )
    if error is not None:
        response["HX-Reswap"] = "none"
        return _toast(response, error, category="error")
    return _toast(response, text)


def _boot_camp_enrollment(pk):
    enrollment = get_object_or_404(
        Enrollment.objects.select_related("flow", "person", "current_step"), pk=pk
    )
    if not services.is_boot_camp(enrollment):
        raise Http404
    return enrollment


def _act(request, enrollment, action):
    try:
        text = action()
    except ValidationError as error:
        return _section(request, enrollment, error=" ".join(error.messages))
    except OSError:
        logger.exception("Sending a boot camp form link failed")
        return _section(
            request, enrollment, error="The email didn't send. Try again later."
        )
    return _section(request, enrollment, text=text)


@require_POST
@staff_required
def request_form_view(request, enrollment_pk):
    """Make a link for POST kind of form in their session"""
    enrollment = _boot_camp_enrollment(enrollment_pk)

    def action():
        form_request = applicant_forms.request_form(
            enrollment, request.POST.get("kind")
        )
        return f"{form_request.get_kind_display()} link ready."

    return _act(request, enrollment, action)


def _form_request(pk):
    form_request = get_object_or_404(
        FormRequest.objects.select_related(
            "enrollment__flow", "enrollment__person", "session"
        ),
        pk=pk,
    )
    return form_request, form_request.enrollment


@require_POST
@staff_required
def send_link_view(request, pk):
    form_request, enrollment = _form_request(pk)

    def action():
        applicant_forms.send_link(form_request, request.user, request)
        return f"Emailed the {form_request.get_kind_display().lower()} link."

    return _act(request, enrollment, action)


@require_POST
@staff_required
def reopen_view(request, pk):
    form_request, enrollment = _form_request(pk)

    def action():
        applicant_forms.reopen(form_request, request.user)
        return f"Reopened the {form_request.get_kind_display().lower()}."

    return _act(request, enrollment, action)


@require_POST
@staff_required
def clear_flag_view(request, pk):
    form_request, enrollment = _form_request(pk)

    def action():
        applicant_forms.clear_flag(form_request, request.user)
        return f"Marked the {form_request.get_kind_display().lower()} as checked."

    return _act(request, enrollment, action)


def _emails_section(request, enrollment, text=None, error=None):
    """The enrollment's Boot camp emails section, with a toast"""
    enrollment.refresh_from_db()
    panel.add_emails([enrollment])
    response = render(
        request, "bootcamp/partials/emails_section.html", {"enrollment": enrollment}
    )
    if error is not None:
        response["HX-Reswap"] = "none"
        return _toast(response, error, category="error")
    return _toast(response, text)


@require_POST
@staff_required
def pause_view(request, enrollment_pk):
    enrollment = _boot_camp_enrollment(enrollment_pk)
    paused = request.POST.get("paused") == "1"
    panel.set_paused(enrollment, paused, request.user, request.POST.get("reason", ""))
    text = (
        "Paused their boot camp emails."
        if paused
        else "Resumed their boot camp emails."
    )
    return _emails_section(request, enrollment, text=text)


@require_POST
@staff_required
def send_now_view(request, enrollment_pk):
    enrollment = _boot_camp_enrollment(enrollment_pk)
    try:
        message = panel.send_now(
            enrollment, request.POST.get("touchpoint", ""), request.user
        )
    except ValidationError as error:
        return _emails_section(request, enrollment, error=" ".join(error.messages))
    except OSError:
        logger.exception("Sending a boot camp email by hand failed")
        return _emails_section(
            request, enrollment, error="The email didn't send. Try again later."
        )
    return _emails_section(request, enrollment, text=f"Sent “{message.subject}”.")
