"""Flows people move through (Intake, Resume & Job Search, Boot Camp, ...) and each
person's place in them. Kept free of cold_apply imports so other programs can
reuse it; a person is a User. Lead flows (Funding, Outreach) hold hlagents
Leads instead: funders and outreach contacts (docs/designs/completed/hlagents.md §3.6). An
Enrollment or Activity belongs to a person or a lead, never both.

Change enrollments only through pipeline.services, which also writes the
Activity timeline.
"""

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

from hl_main.models import TrackedModel

User = settings.AUTH_USER_MODEL


class FlowQuerySet(models.QuerySet):
    def for_people(self):
        return self.filter(subject=Flow.Subject.PERSON)


class FlowManager(models.Manager.from_queryset(FlowQuerySet)):
    def get_by_natural_key(self, slug):
        return self.get(slug=slug)


class StepManager(models.Manager):
    def get_by_natural_key(self, flow_slug, title):
        return self.get(phase__flow__slug=flow_slug, title=title)


class Flow(models.Model):
    class Subject(models.TextChoices):
        PERSON = "person", "People"
        LEAD = "lead", "Leads"

    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)
    description = models.TextField(blank=True)
    active = models.BooleanField(default=True)
    order = models.IntegerField(default=0)
    # Who the flow's enrollments are: people, or hlagents leads
    subject = models.CharField(
        max_length=20, choices=Subject.choices, default=Subject.PERSON
    )

    objects = FlowManager()

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return self.name

    def natural_key(self):
        """Fixtures refer to flows by slug, as ids differ between databases"""
        return (self.slug,)

    def first_step(self):
        return Step.objects.filter(phase__flow=self).first()


class Phase(models.Model):
    flow = models.ForeignKey(Flow, on_delete=models.CASCADE, related_name="phases")
    title = models.CharField(max_length=200)
    # Copied from cold_apply.Phase: what starts and ends the phase, and its result
    start = models.CharField(max_length=200, blank=True)
    end = models.CharField(max_length=200, blank=True)
    result = models.CharField(max_length=200, blank=True)
    order = models.IntegerField(default=0)

    class Meta:
        ordering = ["flow__order", "flow_id", "order", "id"]

    def __str__(self):
        return f"{self.flow}: {self.title}"


class Step(models.Model):
    class Owner(models.TextChoices):
        PARTICIPANT = "Participant", "Participant"
        HIRED_LABS = "Hired Labs", "Hired Labs"

    phase = models.ForeignKey(Phase, on_delete=models.CASCADE, related_name="steps")
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    order = models.IntegerField(default=0)
    owner = models.CharField(
        max_length=20, choices=Owner.choices, default=Owner.HIRED_LABS
    )
    # "app_label.codename". Only users with this permission can move an
    # enrollment off this step (e.g. Verify Veteran Status).
    required_permission = models.CharField(max_length=100, blank=True)
    # Who the step applies to, as a key the owning app interprets (IDEA-011: "veteran",
    # "formerly_incarcerated", see userprofile/intake.py). Blank or NULL means everyone.
    # Nullable so rows inserted by migrations that predate this column still save.
    applies_to = models.CharField(max_length=50, blank=True, null=True)
    # A final step: enrollments can only be completed from one (e.g. Graduated)
    completes_flow = models.BooleanField(default=False)

    objects = StepManager()

    class Meta:
        ordering = [
            "phase__flow__order",
            "phase__flow_id",
            "phase__order",
            "phase_id",
            "order",
            "id",
        ]

    def __str__(self):
        return f"{self.phase.title}: {self.title}"

    def natural_key(self):
        """Fixtures refer to steps by flow slug and title (IDEA-012 §3.10)"""
        return (self.phase.flow.slug, self.title)

    natural_key.dependencies = ["pipeline.flow"]

    @property
    def flow(self):
        return self.phase.flow

    def next_step(self):
        """The step after this one in its flow, or None if it's the last"""
        steps = list(
            Step.objects.filter(phase__flow_id=self.phase.flow_id).values_list(
                "pk", flat=True
            )
        )
        index = steps.index(self.pk)
        return Step.objects.get(pk=steps[index + 1]) if index + 1 < len(steps) else None


class Enrollment(TrackedModel):
    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        PAUSED = "paused", "Paused"
        # Soft rejection (e.g. unclear DD214): undone when the person responds
        REJECTED = "rejected", "Rejected"
        NO_SHOW = "no_show", "No show"
        COMPLETED = "completed", "Completed"
        # Left before taking part (e.g. before their boot camp session started)
        WITHDRAWN = "withdrawn", "Withdrawn"
        # Took part (e.g. an active boot camp student) but didn't finish
        DROPPED = "dropped", "Dropped"

    # Statuses that close the enrollment. pipeline.services.reopen undoes them.
    ENDED_STATUSES = {Status.COMPLETED, Status.WITHDRAWN, Status.DROPPED}

    # Exactly one of person and lead is set, matching the flow's subject
    person = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="enrollments",
    )
    lead = models.ForeignKey(
        "hlagents.Lead",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="enrollments",
    )
    flow = models.ForeignKey(Flow, on_delete=models.PROTECT, related_name="enrollments")
    current_step = models.ForeignKey(
        Step, on_delete=models.PROTECT, related_name="enrollments"
    )
    assignee = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_enrollments",
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.ACTIVE
    )
    step_entered_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        permissions = [
            # Lead flows (Funding, Outreach) on the dashboard, for non-staff such as
            # volunteers in the Agents group (docs/designs/in-progress/volunteer-logins.md §3.3)
            ("work_lead_flows", "Can view and work Funding and Outreach enrollments"),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["person", "flow"],
                condition=Q(ended_at__isnull=True),
                name="one_open_enrollment_per_flow",
            ),
            models.UniqueConstraint(
                fields=["lead", "flow"],
                condition=Q(ended_at__isnull=True),
                name="one_open_lead_enrollment_per_flow",
            ),
            models.CheckConstraint(
                check=Q(person__isnull=False, lead__isnull=True)
                | Q(person__isnull=True, lead__isnull=False),
                name="enrollment_person_or_lead",
            ),
        ]

    def __str__(self):
        return f"{self.label}: {self.flow} ({self.get_status_display()})"

    @property
    def subject(self):
        """The person or lead enrolled"""
        return self.person if self.person_id else self.lead

    @property
    def label(self):
        """The person's name or email, or the lead's name, org or email"""
        if self.person_id:
            return self.person.get_full_name() or self.person.email
        return str(self.lead)

    @property
    def is_ended(self):
        return self.ended_at is not None

    @property
    def days_in_step(self):
        return (timezone.now() - self.step_entered_at).days


class Activity(models.Model):
    class Kind(models.TextChoices):
        NOTE = "note", "Note"
        EMAIL = "email", "Email"
        PHONE = "phone", "Phone"
        IN_PERSON = "in_person", "In person"
        ENROLLED = "enrolled", "Enrolled"
        STEP_CHANGE = "step_change", "Step change"
        ASSIGNEE_CHANGE = "assignee_change", "Assignee change"
        STATUS_CHANGE = "status_change", "Status change"
        DOCUMENT_OPENED = "document_opened", "Document opened"
        SESSION_CHANGE = "session_change", "Boot camp session"
        FORM = "form", "Boot camp form"
        # Leads (hlagents)
        LEAD_FOUND = "lead_found", "Found by agent"
        LEAD_IMPORTED = "lead_imported", "Imported"
        LEAD_EDITED = "lead_edited", "Edited"
        REVIEW = "review", "Review"
        OPT_OUT = "opt_out", "Opt-out"

    # Kinds staff can write by hand; the rest are recorded by pipeline.services
    CONTACT_KINDS = {Kind.NOTE, Kind.EMAIL, Kind.PHONE, Kind.IN_PERSON}

    # Exactly one of person and lead is set
    person = models.ForeignKey(
        User, on_delete=models.CASCADE, null=True, blank=True, related_name="activities"
    )
    lead = models.ForeignKey(
        "hlagents.Lead",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="activities",
    )
    enrollment = models.ForeignKey(
        Enrollment,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="activities",
    )
    kind = models.CharField(max_length=20, choices=Kind.choices)
    text = models.TextField(blank=True)
    from_value = models.CharField(max_length=200, blank=True)
    to_value = models.CharField(max_length=200, blank=True)
    actor = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="activities_performed",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name_plural = "Activities"
        indexes = [
            models.Index(fields=["person", "-created_at"]),
            models.Index(fields=["lead", "-created_at"]),
        ]
        constraints = [
            models.CheckConstraint(
                check=Q(person__isnull=False, lead__isnull=True)
                | Q(person__isnull=True, lead__isnull=False),
                name="activity_person_or_lead",
            ),
        ]

    def __str__(self):
        return f"{self.person or self.lead}: {self.get_kind_display()} ({self.created_at:%Y-%m-%d})"

    @property
    def is_contact(self):
        """Written by staff (a note or contact) rather than recorded by a change"""
        return self.kind in self.CONTACT_KINDS
