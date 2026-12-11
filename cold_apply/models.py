from django.conf import settings
from django.db import models
from django.urls import reverse

from hl_main.models import TrackedModel
from rates.models import Country
from resume.models import Bullet, Organization, Position

# Create your models here.

User = settings.AUTH_USER_MODEL


class Participant(TrackedModel):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    active = models.BooleanField(default=True)

    def get_absolute_url(self):
        return reverse("cold_apply:participant_detail", kwargs={"pk": self.pk})

    class Meta:
        verbose_name_plural = "Participants"
        ordering = ["-created_at"]


class JobQuerySet(models.QuerySet):
    def rejected(self):
        return self.filter(status_reason="Rejected")

    def open(self):
        return self.filter(status="Open")

    def closed(self):
        return self.filter(status="Closed")

    def new(self):
        return self.filter(status="New")


# This refers to open jobs, not to jobs a participant has already had in the past
class Job(models.Model):
    STATUSES = [
        ("New", "New"),
        ("Open", "Open"),
        ("Closed", "Closed"),
    ]
    REASONS = [
        ("In Progress", "In Progress"),
        ("Employer Closed", "Employer Closed"),
        ("Admin Rejected", "Admin Rejected"),
        ("Candidate Rejected", "Candidate Rejected"),
        ("Cycle Complete", "Cycle Complete"),
    ]
    company = models.ForeignKey(Organization, on_delete=models.SET_NULL, null=True)
    company_detail = models.CharField(max_length=100, blank=True)
    participant = models.ForeignKey(Participant, on_delete=models.SET_NULL, null=True)
    title = models.ForeignKey(Position, on_delete=models.SET_NULL, null=True)
    description = models.TextField()
    status = models.CharField(max_length=20, choices=STATUSES, default="Open")
    status_reason = models.CharField(
        max_length=100, choices=REASONS, blank=True, default=""
    )
    application_link = models.URLField(blank=True, default="", max_length=500)
    application_agent = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, related_name="job_created_by", null=True
    )
    updated_at = models.DateTimeField(auto_now=True)
    updated_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, related_name="job_updated_by", null=True
    )
    posted_at = models.DateTimeField(null=True)
    salary = models.CharField(max_length=100, blank=True)

    # might not be able to reconcile location info to a location in the db
    # so save original string as location_detail and try to match later
    location_detail = models.CharField(max_length=100, blank=True)
    location = models.ForeignKey(
        "cold_apply.Location", on_delete=models.SET_NULL, null=True, blank=True
    )
    # if not remote then leave blank.
    # examples: '2 days a week in office' or 'Work from home'
    remote = models.CharField(max_length=50, blank=True)

    # the identifier for the job from the job board
    source_id = models.CharField(max_length=200, blank=True)
    auto_generated = models.BooleanField(default=False)

    objects = JobQuerySet.as_manager()

    class Meta:
        verbose_name_plural = "Jobs"

    def __str__(self):
        return f"{self.company}: {self.title}, {self.status}"

    @property
    def decoded(self):
        return bytes(self.description).decode("utf-8")


# Results of keyword analysis algorithm. There is one per job, and it is overwritten whenever a new keyword analysis
# is run.
class KeywordAnalysis(models.Model):
    job = models.ForeignKey(Job, on_delete=models.CASCADE)
    unigram = models.CharField(max_length=200)
    bigram = models.CharField(max_length=200)
    trigram = models.CharField(max_length=200)

    class Meta:
        verbose_name_plural = "Keyword Analyses"

    def __str__(self):
        return f"{self.job}"


class WeightedBullet(models.Model):
    participant = models.ForeignKey(Participant, on_delete=models.CASCADE)
    position = models.ForeignKey(Position, on_delete=models.PROTECT)
    bullet = models.ForeignKey(Bullet, on_delete=models.CASCADE)
    weight = models.FloatField()

    class Meta:
        verbose_name_plural = "Weighted Bullets"
        ordering = ["-weight"]

    def __str__(self):
        return f"{self.participant.name}: {self.position.title} {self.bullet.text} ({self.weight})"

    @property
    def weight_display(self):
        return f"({self.weight})"


class BulletKeyword(models.Model):
    bullet = models.ForeignKey(Bullet, on_delete=models.CASCADE)
    unigram = models.CharField(max_length=200)
    bigram = models.CharField(max_length=200)
    trigram = models.CharField(max_length=200)

    class Meta:
        verbose_name_plural = "Bullet Keywords"

    def __str__(self):
        return f"{self.bullet.text}: {self.unigram}, {self.bigram}, {self.trigram}"


class Skill(models.Model):
    TYPES = [
        ("Hard", "Hard"),
        ("Soft", "Soft"),
    ]
    title = models.CharField(max_length=200)
    type = models.CharField(max_length=200, choices=TYPES, default="Hard")

    class Meta:
        verbose_name_plural = "Skills"

    def __str__(self):
        return self.title


class SkillBullet(models.Model):
    skill = models.ForeignKey(Skill, on_delete=models.CASCADE)
    bullet = models.ForeignKey(Bullet, on_delete=models.CASCADE)

    class Meta:
        verbose_name_plural = "Skill Bullets"

    def __str__(self):
        return f"{self.skill.title}: {self.bullet.text}"


class State(models.Model):
    name = models.CharField(max_length=200)
    abbreviation = models.CharField(max_length=2)

    class Meta:
        verbose_name_plural = "States"

    def __str__(self):
        return f"{self.name}, {self.abbreviation}"


class Location(models.Model):
    city = models.CharField(max_length=200)
    state = models.ForeignKey(State, on_delete=models.SET_NULL, null=True)
    country = models.ForeignKey(Country, on_delete=models.SET_NULL, null=True)
    # See resume.models.Organization.created_by
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name_plural = "Locations"
        unique_together = ["city", "state", "country"]

    def __str__(self):
        if self.country.name != "United States":
            return f"{self.city}, {self.state.name} - {self.country.name}"
        return f"{self.city}, {self.state.abbreviation}"

    def get_absolute_url(self):
        return reverse("cold_apply:location_detail", kwargs={"pk": self.pk})


class DatePostedFilter(models.Choices):
    TODAY = "today"
    THREE_DAYS = "3days"
    WEEK = "week"
    MONTH = "month"
    ALL = "all"


class JobSearch(models.Model):
    search_query = models.TextField()
    participant = models.ForeignKey(Participant, on_delete=models.CASCADE)
    keywords_csv = models.TextField()
    date_posted = models.CharField(
        choices=DatePostedFilter.choices, max_length=20, blank=True
    )
    distance_miles = models.IntegerField()
    result_count = models.IntegerField()
    duplicate_count = models.IntegerField()
    duplicates_json = models.JSONField(null=True)

    # who initiated the search
    run_by = models.ForeignKey(User, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    jobs = models.ManyToManyField(Job)

    def __str__(self):
        return f"{self.search_query} (participant {self.participant_id})"
