"""Boot camp sessions (cohorts), seats in them, and the automation that runs a
cohort: email copy, messages sent and per-person pauses
(docs/designs/planned/bootcamp-automation.md).

BootCampSession and BootCampSeat moved here from userprofile; their tables keep
their old names, so no data moved."""

from datetime import time

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

from . import touchpoints
from .rendering import check

User = settings.AUTH_USER_MODEL

DAY_NAMES = {
    "MO": "Monday",
    "TU": "Tuesday",
    "WE": "Wednesday",
    "TH": "Thursday",
    "FR": "Friday",
    "SA": "Saturday",
    "SU": "Sunday",
}
FLYER_MAX_BYTES = 5 * 1024 * 1024


def parse_class_days(value: str) -> list:
    """["TU", "TH"] from "TU,TH". Raises ValidationError for anything else."""
    days = [day.strip().upper() for day in (value or "").split(",") if day.strip()]
    unknown = [day for day in days if day not in DAY_NAMES]
    if not days or unknown:
        raise ValidationError(
            "Class days are two-letter days separated by commas, such as TU,TH."
        )
    return days


def _clock(value: time) -> str:
    """6:00 pm"""
    hour = value.hour % 12 or 12
    return f"{hour}:{value.minute:02d} {'am' if value.hour < 12 else 'pm'}"


def validate_flyer(file):
    if file.size > FLYER_MAX_BYTES:
        raise ValidationError("The flyer must be 5 MB or smaller.")
    if not file.name.lower().endswith(".pdf"):
        raise ValidationError("The flyer must be a PDF.")


class BootCampSession(models.Model):
    """A scheduled coding boot camp cohort. The public site shows the next start
    date on or after today, and "dates to be announced" when there is none."""

    start_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)
    # Boot Camp enrollments with a seat; an enrollment without one is on the waitlist
    enrollments = models.ManyToManyField(
        "pipeline.Enrollment",
        through="BootCampSeat",
        related_name="bootcamp_sessions",
        blank=True,
    )
    # Class details (design §3.2). Optional, so sessions made before them still
    # save; applicant emails need them.
    end_date = models.DateField(null=True, blank=True)
    class_days = models.CharField(max_length=30, default="TU,TH")
    class_start_time = models.TimeField(default=time(18, 0), help_text="Pacific time")
    class_end_time = models.TimeField(default=time(19, 30), help_text="Pacific time")
    meeting_url = models.URLField("Zoom link", max_length=500, blank=True)
    location_note = models.TextField(
        blank=True, help_text="Optional in-person venue, shown as written"
    )
    instructor = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="bootcamp_sessions_taught",
    )
    flyer = models.FileField(
        upload_to="bootcamp/flyers/",
        blank=True,
        validators=[validate_flyer],
        help_text="PDF, at most 5 MB. Attached to every partner email.",
    )
    applicant_emails_enabled = models.BooleanField(
        "Send applicant emails", default=False
    )
    partner_outreach_enabled = models.BooleanField(
        "Send partner outreach", default=False
    )

    class Meta:
        db_table = "userprofile_bootcampsession"
        ordering = ["start_date"]
        permissions = [
            ("manage_sessions", "Can manage boot camp sessions and their emails"),
        ]

    def __str__(self) -> str:
        return f"Boot camp starting {self.start_date.isoformat()}"

    @property
    def label(self) -> str:
        return (
            f"Starts {self.start_date:%b} {self.start_date.day}, {self.start_date.year}"
        )

    @classmethod
    def next_session(cls):
        return (
            cls.objects.filter(start_date__gte=timezone.localdate())
            .order_by("start_date")
            .first()
        )

    @property
    def schedule_text(self) -> str:
        """Tuesdays and Thursdays, 6:00–7:30 pm Pacific"""
        try:
            days = [DAY_NAMES[day] + "s" for day in parse_class_days(self.class_days)]
        except ValidationError:
            return ""
        joined = (
            " and ".join(days)
            if len(days) <= 2
            else ", ".join(days[:-1]) + ", and " + days[-1]
        )
        start, end = _clock(self.class_start_time), _clock(self.class_end_time)
        if start[-2:] == end[-2:]:
            start = start[:-3]
        return f"{joined}, {start}–{end} Pacific"

    def applicant_emails_missing(self) -> list:
        """What must be set before applicant emails can be turned on"""
        missing = []
        if not self.end_date:
            missing.append("end date")
        if not self.class_start_time or not self.class_end_time:
            missing.append("class times")
        if not self.meeting_url:
            missing.append("Zoom link")
        return missing

    def partner_outreach_missing(self) -> list:
        """What must be set before partner outreach can be turned on"""
        return [] if self.flyer else ["flyer"]

    def clean(self):
        errors = {}
        try:
            parse_class_days(self.class_days)
        except ValidationError as error:
            errors["class_days"] = error.messages
        if self.end_date and self.start_date and self.end_date < self.start_date:
            errors["end_date"] = "The end date is before the start date."
        if (
            self.class_start_time
            and self.class_end_time
            and self.class_end_time <= self.class_start_time
        ):
            errors["class_end_time"] = "Classes must end after they start."
        if self.applicant_emails_enabled and self.applicant_emails_missing():
            errors["applicant_emails_enabled"] = (
                "Set the " + ", ".join(self.applicant_emails_missing()) + " first."
            )
        if self.partner_outreach_enabled and self.partner_outreach_missing():
            errors["partner_outreach_enabled"] = "Upload the flyer first."
        if errors:
            raise ValidationError(errors)


class BootCampSeat(models.Model):
    """A Boot Camp enrollment's place in a session: at most one per enrollment.
    Kept here rather than in pipeline so pipeline knows nothing about boot camps."""

    session = models.ForeignKey(
        BootCampSession, on_delete=models.PROTECT, related_name="seats"
    )
    enrollment = models.OneToOneField(
        "pipeline.Enrollment", on_delete=models.CASCADE, related_name="bootcamp_seat"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "userprofile_bootcampseat"

    def __str__(self) -> str:
        return f"{self.enrollment.person} in {self.session}"


class EmailTemplate(models.Model):
    """The wording of one touchpoint's email, edited in admin (design §3.3). The
    layout around it is bootcamp/templates/bootcamp/email/base.*."""

    key = models.CharField(max_length=50, unique=True, choices=touchpoints.CHOICES)
    subject = models.CharField(max_length=200)
    body = models.TextField(
        help_text="Plain text with light Markdown: **bold**, [text](url), "
        "lines starting with - for lists, and a blank line between paragraphs."
    )
    updated_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["key"]
        verbose_name = "email copy"
        verbose_name_plural = "email copy"

    def __str__(self) -> str:
        return self.touchpoint.label if self.touchpoint else self.key

    @property
    def touchpoint(self):
        return touchpoints.BY_KEY.get(self.key)

    @property
    def placeholders(self) -> tuple:
        return self.touchpoint.placeholders if self.touchpoint else ()

    def clean(self):
        errors = {}
        for field in ("subject", "body"):
            problems = check(getattr(self, field), self.placeholders)
            if problems:
                errors[field] = problems
        if errors:
            raise ValidationError(errors)


class Message(models.Model):
    """One boot camp email sent to an enrollment (a person, or a partner lead).
    Claimed before sending, so each touchpoint goes once per enrollment and
    session (design §3.6). key_suffix numbers repeats: the waitlist check-in,
    and Send again."""

    enrollment = models.ForeignKey(
        "pipeline.Enrollment",
        on_delete=models.CASCADE,
        related_name="bootcamp_messages",
    )
    # Null for the waitlist touchpoints, which have no session
    session = models.ForeignKey(
        BootCampSession,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="messages",
    )
    touchpoint = models.CharField(max_length=50, choices=touchpoints.CHOICES)
    key_suffix = models.PositiveIntegerField(default=0)
    sent_at = models.DateTimeField(default=timezone.now)
    subject = models.CharField(max_length=300, blank=True)
    # Null when the site sent it on its own; the staff member for Send now
    sent_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    BACKFILLED = "Sent before automation"

    class Meta:
        ordering = ["-sent_at", "-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["enrollment", "touchpoint", "session", "key_suffix"],
                condition=models.Q(session__isnull=False),
                name="bootcamp_message_once",
            ),
            # NULLs are distinct in a unique index, so waitlist messages need their own
            models.UniqueConstraint(
                fields=["enrollment", "touchpoint", "key_suffix"],
                condition=models.Q(session__isnull=True),
                name="bootcamp_message_once_no_session",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.get_touchpoint_display()} to {self.enrollment.label}"


class BootCampAutomation(models.Model):
    """Staff paused boot camp emails for one enrollment (design §3.8)"""

    enrollment = models.OneToOneField(
        "pipeline.Enrollment",
        on_delete=models.CASCADE,
        related_name="bootcamp_automation",
    )
    paused = models.BooleanField(default=False)
    reason = models.CharField(max_length=300, blank=True)
    paused_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    paused_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "boot camp email pause"

    def __str__(self) -> str:
        state = "paused" if self.paused else "on"
        return f"Emails {state} for {self.enrollment.label}"
