from datetime import datetime, timedelta
from typing import Any, Dict
from django import http

from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied
from django.db.models import ProtectedError
from django.forms import models as model_forms
from django.http import HttpResponse, JsonResponse
from django.http.response import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template import RequestContext
from django.urls import Resolver404, resolve, reverse, reverse_lazy
from django.utils import timezone
from django.template.defaultfilters import pluralize
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods, require_POST
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    FormView,
    ListView,
    RedirectView,
    TemplateView,
    UpdateView,
    View,
)
from django.views.generic.edit import FormMixin

from background_tasks.models import Task, TaskStatusChoices
from background_tasks.queue import is_authorized_task_request, queue_task, work_task
from cold_apply import reference
from cold_apply.guards import (
    OwnedObjectMixin,
    ParticipantAccessMixin,
    ParticipantOrStaffMixin,
    owned_by,
)
from cold_apply.jobs import get_jobs_for_participant
from cold_apply.keywords import extract_keywords
from cold_apply.resume_formatting import (
    group_bullets_by_experience,
    group_bullets_by_skill,
)
from cold_apply.text_generation import TextGenerationError, rewrite_bullet_for_job
from hl_main.mixins import HtmxViewMixin
from rates.models import Country
from resume.models import (
    Bullet,
    CertProjectActivity,
    Concentration,
    Education,
    Experience,
    Organization,
    Overview,
    Position,
)
from resume.pdf import RESUME_TEMPLATE_SECTIONS_JSON, write_template_to_pdf
from userprofile.guards import StaffRequiredMixin, verified_required

from .forms import (
    BulletCreateForm,
    BulletUpdateForm,
    ExperienceForm,
    FindNewJobsForm,
    NewJobSelectionForm,
    OverviewForm,
    ResumeConfigForm,
)
from .models import (
    BulletKeyword,
    Job,
    JobSearch,
    KeywordAnalysis,
    Location,
    Participant,
    Skill,
    WeightedBullet,
)
from .static.scripts.resume_writer.bullet_weighter import hook_after_weighting, weigh
from hl_main.gcs import SIGNED_URL_EXPIRATION, generate_signed_url


@verified_required
def home_view(request):
    if request.user.is_staff:
        return redirect("staff")

    # Not onboarded yet: user_home sends them to onboarding
    if not hasattr(request.user, "participant"):
        return redirect("userprofile:user_home")

    return redirect("cold_apply:participant_detail", request.user.participant.id)


# Old staff pages, replaced by the staff dashboard and workspace
class ParticipantListView(StaffRequiredMixin, RedirectView):
    pattern_name = "staff"


class PhaseListView(StaffRequiredMixin, RedirectView):
    pattern_name = "staff_flows"


class ParticipantUpdateView(StaffRequiredMixin, RedirectView):
    """Steps are changed on the dashboard or the person's workspace now"""

    def get_redirect_url(self, pk):
        return reverse(
            "staff_person", args=[get_object_or_404(Participant, pk=pk).user_id]
        )


# General-use confirmation page for creating and updating.
# TODO: Add details about what was created to context
class ConfirmCreateView(LoginRequiredMixin, TemplateView):
    template_name = "cold_apply/confirm_create.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["now"] = timezone.now()

        return context


# Read Participant details
class ParticipantDetailView(OwnedObjectMixin, FormMixin, DetailView):
    model = Participant
    owner_lookup = "user"
    template_name = "cold_apply/participant_detail.html"
    context_object_name = "participants"
    queryset = Participant.objects.prefetch_related("job_set").all()

    def get_success_url(self) -> str:
        return reverse("cold_apply:participant_detail", args=[self.object.id])

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        form = self.get_form()

        if form.is_valid():
            return self.form_valid(form)
        else:
            return self.form_invalid(form)

    def form_valid(self, form):
        form.save()
        return super().form_valid(form)

    def get_form_kwargs(self):
        return {
            **super().get_form_kwargs(),
            "participant": self.object,
            "user": self.request.user,
        }

    def get_form_class(self):
        return NewJobSelectionForm

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["signed_url"] = "None"
        context["debug"] = settings.DEBUG
        latest_experience = (
            Experience.objects.filter(participant_id=self.kwargs["pk"])
            .order_by("-start_date")
            .first()
        )
        context["latest_experience"] = latest_experience
        context["jobs"] = self.object.job_set.all()
        context["educations"] = Education.objects.filter(
            participant_id=self.kwargs["pk"]
        ).select_related("org", "degree", "concentration")
        context["now"] = timezone.now()
        try:
            context["profile"] = self.object.user.profile
        except ObjectDoesNotExist:
            context["profile"] = None
        if (
            not settings.DEBUG
            and context["profile"] is not None
            and context["profile"].resume
        ):
            context["signed_url"] = generate_signed_url(
                bucket_name=settings.GS_BUCKET_NAME,
                object_name=context["profile"].resume.name,
                expiration=SIGNED_URL_EXPIRATION,
            )

        return context


class ReuseExistingMixin(ParticipantOrStaffMixin):
    """For HtmxViewMixin create views of shared reference data (BUG-030): a value
    that already exists, in any case, is reused instead of added again."""

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        # An exact duplicate is reused too, not refused by the unique check
        form.validate_unique = lambda: None
        return form

    def form_valid(self, form):
        existing = reference.find_existing(self.model, form.cleaned_data)
        if existing is None:
            form.instance.created_by = self.request.user
            return super().form_valid(form)
        self.object = existing
        if "Hx-Request" in self.request.headers:
            return self.htmx_saved_response()
        return redirect(self.get_success_url())


# Organizations
class OrganizationCreateView(ReuseExistingMixin, HtmxViewMixin, CreateView):
    model = Organization
    template_name = "cold_apply/company_add.html"
    htmx_template = "cold_apply/modals/company_add_modal.html"
    empty_response_on_save = True
    refresh_on_save = True
    fields = ["name", "website", "org_type"]

    # TODO OrganizationDetail view for success_url
    success_url = reverse_lazy("staff")


# Titles
class TitleCreateView(ReuseExistingMixin, HtmxViewMixin, CreateView):
    model = Position
    fields = ["title"]
    template_name = "cold_apply/title_create.html"
    htmx_template = "cold_apply/modals/title_create_modal.html"
    empty_response_on_save = True
    refresh_on_save = True
    success_url = reverse_lazy("staff")
    # TODO TitleDetail view for success_url


# Jobs
class JobCreateView(ParticipantAccessMixin, CreateView):
    model = Job
    template_name = "cold_apply/job_create.html"
    fields = [
        "title",
        "company",
        "application_link",
        "description",
        "status",
        "status_reason",
        "location",
    ]

    def get_success_url(self) -> str:
        return reverse("cold_apply:participant_detail", args=[self.kwargs["pk"]])

    def get_context_data(self, **kwargs):
        return {
            **super().get_context_data(**kwargs),
            "participant": Participant.objects.get(id=self.kwargs["pk"]),
            "now": timezone.now(),
        }

    def form_valid(self, form):
        form.instance.participant = Participant.objects.get(id=self.kwargs["pk"])
        form.instance.created_by = self.request.user
        form.instance.updated_by = self.request.user
        return super().form_valid(form)


class JobDetailView(OwnedObjectMixin, DetailView):
    model = Job
    owner_lookup = "participant__user"
    template_name = "cold_apply/job_detail.html"
    context_object_name = "jobs"
    # paginate_by = 10

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Empty until job_keywords_view finds them, which the page asks for once it loads
        context["keywords"] = KeywordAnalysis.objects.filter(job=self.object)

        context["now"] = timezone.now()

        return context


@login_required
@require_http_methods(["POST"])
def job_status_update_modal_view(request, job_id):
    status_form_class = model_forms.modelform_factory(Job, fields=["status"])
    status_form = status_form_class(request.POST)

    job = get_object_or_404(
        owned_by(Job.objects, request.user, "participant__user"), pk=job_id
    )
    if status_form.is_valid():
        job.status = status_form.cleaned_data["status"]

    form_class = model_forms.modelform_factory(Job, fields=JobUpdateView.fields)
    form = form_class(instance=job)

    return render(
        request,
        "cold_apply/modals/job_status_update_modal.html",
        context={"form": form},
    )


class JobUpdateView(HtmxViewMixin, OwnedObjectMixin, UpdateView):
    model = Job
    owner_lookup = "participant__user"
    template_name = "cold_apply/job_update.html"
    empty_response_on_save = True
    refresh_on_save = True

    fields = [
        "title",
        "company",
        "application_link",
        "description",
        "status",
        "status_reason",
        "location",
    ]

    def get_success_url(self) -> str:
        from_url = self.request.GET.get("from")
        try:
            resolve(from_url)
        except Resolver404:
            from_url = reverse(
                "cold_apply:participant_detail", args=[self.object.participant.id]
            )
        return from_url

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["success_url"] = self.get_success_url()
        context["now"] = timezone.now()

        return context


@login_required
@require_POST
def job_keywords_view(request, pk):
    """The job's keywords, found first if it has none. The job page loads this
    with htmx, because the LLM can take a minute."""
    job = get_object_or_404(
        owned_by(Job.objects, request.user, "participant__user"), pk=pk
    )
    if not KeywordAnalysis.objects.filter(job=job).exists():
        extract_keywords(job, request.user)
    return render(
        request,
        "cold_apply/partials/job_keywords.html",
        {"object": job, "keywords": KeywordAnalysis.objects.filter(job=job)},
    )


@login_required
@require_POST
def refresh_keywords(request, pk):
    job = get_object_or_404(
        owned_by(Job.objects, request.user, "participant__user"), pk=pk
    )
    KeywordAnalysis.objects.filter(job=job).delete()
    return redirect(reverse("cold_apply:job_detail", kwargs={"pk": pk}))


@login_required
@require_POST
def delete_job(request, pk):
    job = get_object_or_404(
        owned_by(Job.objects, request.user, "participant__user"), pk=pk
    )
    participant = job.participant_id
    job.delete()
    return redirect(
        reverse("cold_apply:participant_detail", kwargs={"pk": participant})
    )


class ParticipantExperienceListView(ParticipantAccessMixin, ListView):
    model = Experience
    template_name = "cold_apply/participant_experience_list.html"
    context_object_name = "experiences"
    # paginate_by = 10

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        participant = Participant.objects.get(id=self.kwargs["pk"])
        context["participant"] = participant
        context["education"] = Education.objects.filter(participant=participant)
        context["bullets"] = Bullet.objects.filter(experience__participant=participant)
        context["now"] = timezone.now()

        return context

    def get_queryset(self):
        return Experience.objects.filter(participant_id=self.kwargs["pk"]).order_by(
            "-start_date"
        )


class ParticipantExperienceBySkillListView(ParticipantAccessMixin, ListView):
    model = Skill
    template_name = "cold_apply/participant_experience_by_skill_list.html"
    context_object_name = "skills"

    def get_context_data(self, **kwargs: Any) -> Dict[str, Any]:
        return {
            **super().get_context_data(**kwargs),
            "participant": Participant.objects.get(pk=self.kwargs["pk"]),
            "uncategorised_bullets": Bullet.objects.filter(
                experience__participant_id=self.kwargs["pk"], skills__isnull=True
            ),
            "now": timezone.now(),
        }

    def get_queryset(self):
        # get all skills for participant with tagged bullets
        # bullets can duplicate within skills
        return (
            self.model.objects.prefetch_related("bullet_set")
            .filter(bullet__experience__participant_id=self.kwargs["pk"])
            .distinct()
        )


class EducationCreateView(ParticipantAccessMixin, CreateView):
    model = Education
    template_name = "cold_apply/education_create.html"
    fields = ["degree", "concentration", "org"]

    # form_class = ExperienceForm

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["participant"] = Participant.objects.get(id=self.kwargs["pk"])
        context["now"] = timezone.now()

        return context

    def get_success_url(self) -> str:
        return reverse(
            "cold_apply:confirm_add_education",
        )

    def form_valid(self, form):
        form.instance.participant_id = self.kwargs["pk"]
        return super().form_valid(form)


class EducationUpdateView(OwnedObjectMixin, UpdateView):
    model = Education
    owner_lookup = "participant__user"
    template_name = "cold_apply/education_update.html"
    fields = ["degree", "concentration", "org"]

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["now"] = timezone.now()
        context["participant"] = self.object.participant

        return context

    def form_valid(self, form):
        education = form.save(commit=False)
        education.save()
        return redirect(reverse("cold_apply:confirm_update_education"))


class ConcentrationCreateView(ReuseExistingMixin, HtmxViewMixin, CreateView):
    model = Concentration
    template_name = "cold_apply/concentration_create.html"
    htmx_template = "cold_apply/modals/concentration_create_modal.html"
    empty_response_on_save = True
    refresh_on_save = True
    fields = ["name"]
    success_url = reverse_lazy("staff")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["now"] = timezone.now()

        return context


@login_required
@require_POST
def delete_exp(request, pk):
    exp = get_object_or_404(
        owned_by(Experience.objects, request.user, "participant__user"), pk=pk
    )
    participant_id = exp.participant_id

    exp.delete()
    return redirect(
        reverse("cold_apply:participant_experience_list", kwargs={"pk": participant_id})
    )


@login_required
@require_POST
def delete_education(request, pk):
    education = get_object_or_404(
        owned_by(Education.objects, request.user, "participant__user"), pk=pk
    )
    participant_id = education.participant_id
    education.delete()
    return redirect(
        reverse("cold_apply:participant_experience_list", kwargs={"pk": participant_id})
    )


@login_required
@require_POST
def delete_bullet(request, pk):
    bullet = get_object_or_404(
        owned_by(
            Bullet.objects.select_related("experience"),
            request.user,
            "experience__participant__user",
        ),
        pk=pk,
    )
    WeightedBullet.objects.filter(bullet=bullet).delete()
    BulletKeyword.objects.filter(bullet=bullet).delete()
    participant_id = bullet.experience.participant_id
    bullet.delete()
    if "Hx-Request" in request.headers:
        response = HttpResponse(status=204, headers={"Hx-Refresh": "true"})
        return response
    return redirect(
        reverse("cold_apply:participant_experience_list", kwargs={"pk": participant_id})
    )


@login_required
def configure_tailored_resume_view(request, job_pk):
    job = get_object_or_404(
        owned_by(
            Job.objects.select_related("participant"), request.user, "participant__user"
        ),
        pk=job_pk,
    )
    experiences = Experience.objects.filter(participant=job.participant)
    skills = Skill.objects.filter(
        bullet__experience__participant=job.participant
    ).distinct()
    certifications = CertProjectActivity.objects.filter(participant=job.participant)

    if request.method == "POST":
        form = ResumeConfigForm(
            request.POST,
            experiences=experiences,
            skills=skills,
            certifications=certifications,
        )
    else:
        form = ResumeConfigForm(
            request.GET or None,
            experiences=experiences,
            skills=skills,
            certifications=certifications,
        )
    # request.GET = QueryDict()
    return render(
        request,
        "cold_apply/configure_tailored_resume.html",
        context={
            "form": form,
            "job": job,
            "resume_template_sections_json": RESUME_TEMPLATE_SECTIONS_JSON,
        },
    )


def weigh_bullets(bullets, job, keywords):
    for bullet in bullets:
        weight = weigh(bullet=bullet, jd_keywords=keywords)

        weighted_bullet = hook_after_weighting(
            weight,
            participant_id=job.participant.id,
            position_id=job.title.id,
            bullet_id=bullet.id,
        )

    return WeightedBullet.objects.filter(bullet_id__in=bullets)


@login_required
@require_http_methods(["GET"])
def tailored_resume_view(request, job_pk):
    job = get_object_or_404(
        owned_by(
            Job.objects.select_related(
                "title",
                "participant__user__profile",
            ).prefetch_related("keywordanalysis_set"),
            request.user,
            "participant__user",
        ),
        pk=job_pk,
    )
    job.participant.experience_set.first()

    experiences = Experience.objects.filter(participant=job.participant).order_by(
        "-start_date"
    )

    skills = Skill.objects.filter(
        bullet__experience__participant=job.participant
    ).distinct()
    certifications = CertProjectActivity.objects.filter(participant=job.participant)

    form = ResumeConfigForm(
        request.GET,
        skills=skills,
        experiences=experiences,
        certifications=certifications,
    )

    if form.is_valid():
        bullets_content = form.cleaned_data["bullets_content"]

        # delete existing weightings
        WeightedBullet.objects.filter(participant=job.participant).delete()

        bullets = Bullet.objects.filter(
            experience__participant=job.participant
        ).order_by("-experience__start_date")

        keywords = job.keywordanalysis_set.all()
        overview = Overview.objects.filter(
            participant=job.participant, title=job.title
        ).first()
        education = Education.objects.filter(participant=job.participant)
        certifications = form.cleaned_data["certifications"]

        context = {}

        if bullets_content == "chronological":
            bullets = bullets.filter(experience_id__in=form.cleaned_data["experiences"])

            weighted_bullets = weigh_bullets(bullets, job, keywords)
            weighted_bullets = weighted_bullets.select_related(
                "bullet__experience"
            ).order_by(
                "-bullet__experience__start_date",
                "-weight",
            )

            context["chronological_experiences"] = group_bullets_by_experience(
                weighted_bullets
            )

        elif bullets_content == "skills":
            weighted_bullets = weigh_bullets(bullets, job, keywords)
            weighted_bullets = list(
                weighted_bullets.select_related("bullet__experience").prefetch_related(
                    "bullet__skills"
                )
            )

            skills = (
                Skill.objects.filter(
                    bullet__experience__participant=job.participant,
                    id__in=form.cleaned_data["skills"],
                )
                # exclude skills being rendered in the main bullets
                .distinct()
            )

            context["skills_with_bullets"] = group_bullets_by_skill(
                weighted_bullets, skills
            )

        cert_varities = list(
            certifications.values_list("variety", flat=True).distinct()
        )

        if cert_varities:
            cert_varities = [
                "Activities" if cert == "Activity" else f"{cert}s"
                for cert in sorted(cert_varities)
            ]
            if len(cert_varities) == 1:
                cert_section_title = cert_varities[0]
            else:
                cert_section_title = (
                    ", ".join(cert_varities[:-1]) + " & " + cert_varities[-1]
                )
            context["cert_section_title"] = cert_section_title

        context.update(
            {
                "bullets_content": bullets_content,
                "job": job,
                "title": job.title,
                "overview": overview,
                "participant": job.participant,
                "user": job.participant.user,
                "profile": job.participant.user.profile,
                "education": education,
                "now": timezone.now(),
                "form": form,
                "skills": form.cleaned_data["extra_skills"],
                "certifications": certifications,
            }
        )
        resume_template = f"resume/resume_{form.cleaned_data['resume_template']}.html"

        if form.cleaned_data.get("preview", False) is True:
            return render(request, resume_template, context=context)

        pdf_content = write_template_to_pdf(request, resume_template, context=context)
        response = HttpResponse(pdf_content, content_type="application/pdf")
        # response['Content-Disposition'] = 'attachment; filename=test.pdf'
        return response

    return redirect(reverse("cold_apply:configure_tailored_resume", args=[job.pk]))


class OverviewDetailView(HtmxViewMixin, OwnedObjectMixin, DetailView):
    model = Overview
    owner_lookup = "participant__user"
    htmx_template = "cold_apply/partials/overview_detail.html"
    template_name = "cold_apply/overview_detail.html"
    context_object_name = "overview"


class OverviewCreateView(HtmxViewMixin, ParticipantAccessMixin, CreateView):
    form_class = OverviewForm
    template_name = "cold_apply/overview_create.html"
    htmx_template = "cold_apply/partials/overview_create_form.html"
    position: Position = None
    job: Job = None
    refresh_on_save = True

    def get_form_kwargs(self) -> Dict[str, Any]:
        return {
            **super().get_form_kwargs(),
            "position": self.position,
            "job": self.job,
            "user": self.request.user,
        }

    def get_form(self, form_class=None):
        self.position = Position.objects.get(id=self.kwargs["position_pk"])
        self.job = get_object_or_404(
            Job, pk=self.kwargs["job_pk"], participant_id=self.kwargs["pk"]
        )
        return super().get_form(form_class)

    def get_context_data(self, **kwargs: Any) -> Dict[str, Any]:
        return {
            **super().get_context_data(**kwargs),
            "participant": Participant.objects.get(id=self.kwargs["pk"]),
            "position": self.position,
            "job": self.job,
        }

    def form_valid(self, form):
        form.instance.participant_id = self.kwargs["pk"]
        try:
            return super().form_valid(form)
        except TextGenerationError as e:
            form.add_error(None, str(e))
            return self.form_invalid(form)


class OverviewUpdateView(HtmxViewMixin, OwnedObjectMixin, UpdateView):
    model = Overview
    owner_lookup = "participant__user"
    fields = ["text"]
    refresh_on_save = True
    template_name = "cold_apply/overview_update.html"
    htmx_template = "cold_apply/partials/overview_update_form.html"

    def form_valid(self, form):
        form.instance.auto_generated = False
        return super().form_valid(form)


class OverviewDeleteView(HtmxViewMixin, OwnedObjectMixin, DeleteView):
    model = Overview
    owner_lookup = "participant__user"
    template_name = "cold_apply/overview_delete.html"
    refresh_on_save = True

    def get_success_url(self) -> str:
        job = self.object.participant.job_set.filter(title=self.object.title).first()
        if job is None:
            return reverse(
                "cold_apply:participant_detail", args=[self.object.participant_id]
            )
        return reverse("cold_apply:configure_tailored_resume", args=[job.id])


class ExperienceCreateView(ParticipantAccessMixin, CreateView):
    model = Experience
    template_name = "cold_apply/experience_create.html"
    form_class = ExperienceForm

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["participant"] = Participant.objects.get(id=self.kwargs["pk"])
        context["now"] = timezone.now()

        return context

    def form_valid(self, form):
        form.instance.participant_id = self.kwargs["pk"]
        experience = form.save()

        return redirect(
            reverse(
                "cold_apply:participant_experience_list",
                kwargs={"pk": self.kwargs["pk"]},
            )
        )


# TODO: ExperienceUpdateView


class ExperienceUpdateView(OwnedObjectMixin, UpdateView):
    model = Experience
    owner_lookup = "participant__user"
    template_name = "cold_apply/experience_update.html"
    fields = ["start_date", "end_date", "org", "position"]
    context_object_name = "experience"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["now"] = timezone.now()

        return context

    def form_valid(self, form):
        form.save()
        return redirect(reverse("cold_apply:confirm_update_experience"))


# TODO: ExperienceDetailView


class BulletCreateView(HtmxViewMixin, ParticipantAccessMixin, CreateView):
    """For creating bullets when the experience id is known"""

    model = Bullet
    template_name = "cold_apply/bullet_create.html"
    htmx_template = "cold_apply/partials/bullet_create_form.html"
    form_class = BulletCreateForm
    refresh_on_save = True

    def get_form_kwargs(self) -> Dict[str, Any]:
        return {
            **super().get_form_kwargs(),
            "participant": Participant.objects.get(id=self.kwargs["pk"]),
            "user": self.request.user,
        }

    def get_initial(self) -> Dict[str, Any]:
        experience_id = self.request.GET.get("experience")
        skills = self.request.GET.get("skills")
        return {
            **super().get_initial(),
            "experience": experience_id,
            "skills": skills,
        }

    def form_valid(self, form):
        try:
            return super().form_valid(form)
        except TextGenerationError as e:
            form.add_error(None, str(e))
            return self.form_invalid(form)

    def get_context_data(self, **kwargs: Any) -> Dict[str, Any]:
        return {
            **super().get_context_data(**kwargs),
            "participant": Participant.objects.get(id=self.kwargs["pk"]),
        }

    def get_success_url(self) -> str:
        return reverse("cold_apply:bullet_detail", kwargs={"pk": self.object.id})


@login_required
@require_POST
def regenerate_bullet_view(request, bullet_id, job_id):
    bullet = get_object_or_404(
        owned_by(Bullet.objects, request.user, "experience__participant__user"),
        pk=bullet_id,
    )
    job = get_object_or_404(
        owned_by(Job.objects, request.user, "participant__user"), pk=job_id
    )

    try:
        rewritten_text = rewrite_bullet_for_job(bullet, job, user=request.user)
    except TextGenerationError as e:
        return HttpResponse(str(e), status=502)
    bullet.text = rewritten_text
    bullet.auto_generated = True
    bullet.save()
    return HttpResponse(status=204, headers={"Hx-Refresh": "true"})


class BulletUpdateView(HtmxViewMixin, OwnedObjectMixin, UpdateView):
    model = Bullet
    owner_lookup = "experience__participant__user"
    template_name = "cold_apply/participant_update.html"
    htmx_template = "cold_apply/partials/bullet_update_form.html"
    refresh_on_save = True
    form_class = BulletUpdateForm

    def get_form_kwargs(self) -> Dict[str, Any]:
        return {
            **super().get_form_kwargs(),
            "participant": self.object.experience.participant,
        }

    def get_success_url(self) -> str:
        return reverse("cold_apply:bullet_detail", kwargs={"pk": self.object.id})

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # participant_update.html (the non-HTMX page) links back to the participant
        context["participant"] = self.object.experience.participant
        if self.kwargs.get("experience_pk"):
            experience = Experience.objects.get(id=self.kwargs["experience_pk"])
            context["experience"] = experience

        context["now"] = timezone.now()

        if job_id := self.kwargs.get("job_id"):
            context["job"] = get_object_or_404(
                owned_by(Job.objects, self.request.user, "participant__user"), pk=job_id
            )

        return context


# TODO: BulletDetailView
class BulletDetailView(HtmxViewMixin, OwnedObjectMixin, DetailView):
    model = Bullet
    owner_lookup = "experience__participant__user"
    htmx_template = "cold_apply/partials/bullet_detail_li.html"
    template_name = "cold_apply/bullet_detail.html"
    context_object_name = "bullet"

    def get_context_data(self, **kwargs: Any) -> Dict[str, Any]:
        context = super().get_context_data()
        if job_id := self.kwargs.get("job_id"):
            job = get_object_or_404(
                owned_by(Job.objects, self.request.user, "participant__user"), pk=job_id
            )
            context["job"] = job

        return context


# TODO View interactions using generic ListView

# TODO View interaction details using generic DetailView


# TODO View applicant list using generic ListView (login required)
class PositionCreateView(ReuseExistingMixin, HtmxViewMixin, CreateView):
    model = Position
    htmx_template = "cold_apply/modals/position_create_modal.html"
    empty_response_on_save = True
    refresh_on_save = True
    fields = ["title"]
    success_url = reverse_lazy("staff")


class LocationCreateView(ReuseExistingMixin, HtmxViewMixin, CreateView):
    fields = ["city", "state", "country"]
    model = Location
    template_name = "cold_apply/location_create.html"
    htmx_template = "cold_apply/modals/location_create_modal.html"
    empty_response_on_save = True
    refresh_on_save = True
    success_url = reverse_lazy("cold_apply:reference_list", args=["locations"])

    def get_initial(self) -> Dict[str, Any]:
        return {"country": Country.objects.get(name="United States")}


class LocationDetailView(ParticipantOrStaffMixin, DetailView):
    model = Location
    template_name = "cold_apply/location_detail.html"

    def get_queryset(self):
        return reference.visible(Location, self.request.user)


class ReferenceMixin(ParticipantOrStaffMixin):
    """Pages for one kind of reference data, from the URL's kind or as_view(kind=...)"""

    kind = None

    def dispatch(self, request, *args, **kwargs):
        self.ref = reference.KINDS.get(kwargs.get("kind", self.kind))
        if self.ref is None:
            raise http.Http404
        return super().dispatch(request, *args, **kwargs)

    def list_url(self):
        return reverse("cold_apply:reference_list", args=[self.ref.slug])

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["ref"] = self.ref
        context["kinds"] = reference.KINDS.values()
        return context


class ReferenceListView(ReferenceMixin, ListView):
    """Staff see every row; participants see what they added"""

    template_name = "cold_apply/reference_list.html"
    paginate_by = 50

    def get_queryset(self):
        rows = reference.visible(self.ref.model, self.request.user)
        query = self.request.GET.get("q", "").strip()
        if query:
            rows = rows.filter(**{f"{self.ref.text_field}__icontains": query})
        return rows.order_by(self.ref.text_field, "pk")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        used = reference.usage(context["object_list"], user)
        context["rows"] = [
            {
                "obj": obj,
                "uses": used[obj.pk][0],
                "can_edit": reference.can_edit(user, obj, used[obj.pk]),
                "can_delete": reference.can_delete(user, obj, used[obj.pk]),
            }
            for obj in context["object_list"]
        ]
        context["q"] = self.request.GET.get("q", "")
        return context


class ReferenceUpdateView(ReferenceMixin, UpdateView):
    template_name = "cold_apply/reference_form.html"

    def get_queryset(self):
        return self.ref.model.objects.all()

    def get_object(self, queryset=None):
        obj = super().get_object(queryset)
        if not reference.can_edit(self.request.user, obj):
            raise PermissionDenied
        return obj

    def get_form_class(self):
        return model_forms.modelform_factory(self.ref.model, fields=self.ref.fields)

    def form_valid(self, form):
        existing = reference.find_existing(
            self.ref.model, form.cleaned_data, exclude_pk=self.object.pk
        )
        if existing:
            # Merging duplicates is IDEA-003
            form.add_error(
                self.ref.text_field, f'"{existing}" already exists. Pick it instead.'
            )
            return self.form_invalid(form)
        form.save()
        messages.success(self.request, f"Saved {self.object}.")
        return redirect(self.list_url())


class ReferenceDeleteView(ReferenceMixin, View):
    http_method_names = ["post"]

    def post(self, request, *args, **kwargs):
        obj = get_object_or_404(
            reference.visible(self.ref.model, request.user), pk=kwargs["pk"]
        )
        uses = reference.uses(obj)
        if uses:
            messages.error(
                request,
                f"{obj} is used by {uses} record{pluralize(uses)}. Change those first.",
            )
            return redirect(self.list_url())
        if not reference.can_delete(request.user, obj):
            raise PermissionDenied
        try:
            obj.delete()
        except ProtectedError:
            # Something started using it since the check
            messages.error(request, f"{obj} is in use now. Change those records first.")
            return redirect(self.list_url())
        messages.success(request, f"Deleted {obj}.")
        return redirect(self.list_url())


@login_required
def find_new_jobs_view(request, participant_id):
    participant = get_object_or_404(
        owned_by(Participant.objects, request.user, "user"), pk=participant_id
    )

    job_searches = JobSearch.objects.filter(participant=participant).order_by(
        "-created_at"
    )[:10]
    last_search = job_searches.first()

    if request.method == "POST":
        form = FindNewJobsForm(request.POST)
        if form.is_valid():
            keywords = form.cleaned_data.get("keywords")
            if keywords:
                keywords = keywords.split(",")
            # get_jobs_for_participant
            task = queue_task(
                reverse("cold_apply:task_get_jobs_for_participant"),
                {
                    "user_id": request.user.id,
                    "participant_id": participant.id,
                    "search_query": form.cleaned_data["query"],
                    "keywords": keywords,
                    "date_posted": form.cleaned_data.get("date_posted"),
                },
            )

            request.session["task_id"] = task.id

            return redirect(
                f"{reverse('cold_apply:participant_detail', args=[participant_id])}#jobs-panel-new-jobs-heading"
            )
    else:
        if last_search:
            form = FindNewJobsForm(
                initial={
                    "query": last_search.search_query,
                    "keywords": last_search.keywords_csv,
                    "date_posted": last_search.date_posted,
                }
            )
        else:
            form = FindNewJobsForm()

    return render(
        request,
        "cold_apply/find_new_jobs.html",
        context={
            "form": form,
            "participant": participant,
            "job_searches": job_searches,
        },
    )


@login_required
def get_task_status_view(request):
    """task_id is appended to request.session in another view
    use that to retrieve the task status.
    If the task is finished, delete the task_id from session
    and return a Hx-Refresh trigger to refresh the current page,
    otherwise if the task is still running, return a alert with
    a loading spinner"""
    timeout = 90

    task_id = request.session.get("task_id")
    if request.session.get("task_request_time") is None:
        request.session["task_request_time"] = datetime.timestamp(timezone.now())

    is_after_timeout = (
        datetime.timestamp(timezone.now())
        > request.session["task_request_time"] + timeout
    )

    task = Task.objects.filter(id=task_id).first()
    context = {"task": task}
    if task is None or task.status == TaskStatusChoices.FAILURE:
        request.session.pop("task_id", None)
        request.session.pop("task_request_time", None)
        context["task"] = None

    elif task.status == TaskStatusChoices.SUCCESS:
        request.session.pop("task_id", None)
        request.session.pop("task_request_time", None)
        return HttpResponse(status=204, headers={"HX-Refresh": "true"})
    else:
        if is_after_timeout or task_id is None:
            request.session.pop("task_id", None)
            request.session.pop("task_request_time", None)
            context["task"] = None

    return render(
        request,
        "cold_apply/partials/task_job_search_status.html",
        context=context,
    )


@csrf_exempt
@require_POST
def task_get_jobs_for_participant(request):
    """Recieve POST from google cloud tasks"""
    if not is_authorized_task_request(request):
        return HttpResponse(status=403)

    task = work_task(request, get_jobs_for_participant)
    # A 5xx makes Cloud Tasks retry the task
    return JsonResponse(
        {"status": task.status}, status=500 if task.has_failed() else 200
    )
