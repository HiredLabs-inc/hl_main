"""Staff pages for boot camp sessions: the list, and each session's details,
roster, seats, partner outreach, email previews and exports."""

from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from . import sessions
from .forms import StaffSessionForm as SessionForm
from .models import BootCampSession, FormTemplate

MANAGE_SESSIONS_PERMISSION = "bootcamp.manage_sessions"
EXPORTS = {kind.value: kind.label for kind in FormTemplate.Kind}


def can_manage_sessions(user) -> bool:
    return user.is_staff and user.has_perm(MANAGE_SESSIONS_PERMISSION)


def manage_sessions_required(view):
    """Staff with bootcamp.manage_sessions: anonymous users are sent to login,
    everyone else gets a 403"""

    @wraps(view)
    def decorator(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not can_manage_sessions(request.user):
            raise PermissionDenied
        return view(request, *args, **kwargs)

    return decorator


@require_GET
@manage_sessions_required
def session_list_view(request):
    today = timezone.localdate()
    every = list(sessions.sessions_with_counts())
    return render(
        request,
        "bootcamp/sessions.html",
        {
            "upcoming": [s for s in reversed(every) if s.start_date >= today],
            "past": [s for s in every if s.start_date < today],
        },
    )


@manage_sessions_required
def session_new_view(request):
    form = SessionForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        session = form.save()
        messages.success(request, f"Added the session that {session.label.lower()}.")
        return redirect("bootcamp:session", session.pk)
    return render(request, "bootcamp/session_new.html", {"form": form})


@manage_sessions_required
def session_view(request, pk):
    session = get_object_or_404(
        BootCampSession.objects.select_related("instructor"), pk=pk
    )
    old = sessions.details(session)
    form = SessionForm(request.POST or None, request.FILES or None, instance=session)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            session = form.save()
        changes = sessions.changes_text(old, sessions.details(session))
        messages.success(request, "Saved the session.")
        if changes and request.POST.get("notify") == "1":
            result = sessions.send_update(session, changes, request.user)
            text = (
                f"Emailed {result.sent} confirmed "
                f"{'person' if result.sent == 1 else 'people'} about the change."
            )
            if result.skipped:
                text += (
                    f" {result.skipped} weren't emailed (paused, do not contact, "
                    "or applicant emails are off)."
                )
            if result.failed:
                messages.error(
                    request,
                    f"{result.failed} update "
                    f"email{'s' if result.failed != 1 else ''} didn't send. Try "
                    "Send now on their person page.",
                )
            messages.success(request, text)
        return redirect("bootcamp:session", session.pk)
    roster = sessions.roster(session)
    confirmed = [
        row
        for row in roster
        if row.enrollment.current_step.title
        in (sessions.services.CONFIRMED_STEP, sessions.schedule.ACTIVE_STEP)
    ]
    context = {
        "session": session,
        "form": form,
        "roster": roster,
        "confirmed_count": len(confirmed),
        "waitlist": sessions.waitlist()
        if session.start_date >= timezone.localdate()
        else None,
        "partners": sessions.partner_status(session),
        "previews": sessions.previews(session),
        "exports": [
            (kind, label, sessions.has_submissions(session, kind))
            for kind, label in EXPORTS.items()
        ],
        "site_enabled": settings.BOOTCAMP_AUTOMATION_ENABLED,
        "applicant_missing": session.applicant_emails_missing(),
        "partner_missing": session.partner_outreach_missing(),
        "can_edit_copy": request.user.has_perm("bootcamp.change_emailtemplate"),
    }
    return render(request, "bootcamp/session.html", context)


@require_POST
@manage_sessions_required
def give_seats_view(request, pk):
    session = get_object_or_404(BootCampSession, pk=pk)
    if session.start_date < timezone.localdate():
        messages.error(request, "That session has started; seats can't be given in it.")
        return redirect("bootcamp:session", session.pk)
    ids = []
    for value in request.POST.getlist("enrollments"):
        try:
            ids.append(int(value))
        except ValueError:
            continue
    seated = sessions.give_seats(session, ids, request.user)
    if seated:
        messages.success(
            request,
            (
                f"Gave {seated} seat{'s' if seated != 1 else ''}. Their commitment "
                "requests follow"
            )
            + (
                " now."
                if session.applicant_emails_enabled
                else " once applicant emails are on."
            ),
        )
    else:
        messages.error(request, "Tick the people to give seats to.")
    return redirect(reverse("bootcamp:session", args=[session.pk]) + "#seats")


def _csv_response(filename):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


@require_GET
@manage_sessions_required
def export_view(request, pk, what):
    session = get_object_or_404(BootCampSession, pk=pk)
    stem = f"boot-camp-{session.start_date.isoformat()}"
    if what == "roster":
        response = _csv_response(f"{stem}-roster.csv")
        sessions.write_roster_csv(response, session)
        return response
    if what not in EXPORTS:
        raise Http404
    response = _csv_response(f"{stem}-{what.replace('_', '-')}.csv")
    sessions.write_responses_csv(response, session, what)
    return response


@require_GET
@manage_sessions_required
def flyer_view(request, pk):
    session = get_object_or_404(BootCampSession, pk=pk)
    if not session.flyer:
        raise Http404
    filename, content, mimetype = sessions.partners.flyer(session)
    response = HttpResponse(content, content_type=mimetype)
    response["Content-Disposition"] = f'inline; filename="{filename}"'
    return response
