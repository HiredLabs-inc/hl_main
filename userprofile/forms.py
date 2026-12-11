import logging
from typing import Any

from allauth.account.adapter import get_adapter
from allauth.account.forms import ResetPasswordForm
from django import forms
from django.conf import settings
from django.utils.translation import gettext as _

from . import turnstile
from .models import Comment, Profile, VeteranProfile

logger = logging.getLogger(__name__)


class HoneypotInput(forms.TextInput):
    """A text input that people never see (components/form_input.html hides
    fields whose widget is_hidden) but form-filling bots do."""

    is_hidden = True

    def __init__(self):
        super().__init__(attrs={"autocomplete": "off", "tabindex": "-1"})


class BotCheckForm(forms.Form):
    """Honeypot plus Cloudflare Turnstile. Templates include
    components/bot_check.html to render the widget. Pass request= so Cloudflare
    also gets the client IP (optional)."""

    BOT_CHECK_ERROR = _("We couldn't confirm you're a person. Please try again.")

    website = forms.CharField(
        required=False, label="Leave this empty", widget=HoneypotInput()
    )

    def __init__(self, *args, request=None, **kwargs):
        self.request = request
        super().__init__(*args, **kwargs)

    @property
    def turnstile_site_key(self):
        return settings.TURNSTILE_SITE_KEY

    def clean(self):
        cleaned_data = super().clean()
        remote_ip = get_adapter().get_client_ip(self.request) if self.request else None
        if self.cleaned_data.get("website") or not turnstile.verify(
            self.data.get(turnstile.RESPONSE_FIELD), remote_ip
        ):
            raise forms.ValidationError(self.BOT_CHECK_ERROR)
        return cleaned_data


class SignupEmailForm(BotCheckForm):
    # User.username holds the email and is limited to 150 characters.
    email = forms.EmailField(
        max_length=150,
        label=_("Email"),
        widget=forms.EmailInput(
            attrs={"autocomplete": "email", "placeholder": _("you@example.com")}
        ),
    )

    field_order = ["email", "website"]

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()


class BotCheckedResetPasswordForm(BotCheckForm, ResetPasswordForm):
    field_order = ["email", "website"]


class ButtonRadioSelectWidget(forms.RadioSelect):
    template_name = "forms/widgets/button_radio_select.html"


class ProfileForm(forms.ModelForm):
    """Signup (onboarding) and profile update. Signup asks for status and
    services; the update page doesn't change status (staff only)."""

    use_required_attribute = False

    STATUS_CHOICES = [
        ("veteran", "Veteran"),
        ("formerly_incarcerated", "Formerly incarcerated"),
        ("both", "Both"),
    ]
    VETERAN_STATUSES = {"veteran", "both"}
    FORMERLY_INCARCERATED_STATUSES = {"formerly_incarcerated", "both"}
    # Shown and required only for veteran status
    VETERAN_FIELDS = [
        "service_branch",
        "military_specialiaty",
        "years_of_service",
        "rank_at_separation",
        "service_doc",
    ]
    PERSONAL_FIELDS = [
        "first_name",
        "last_name",
        "city",
        "state",
        "phone",
        "linkedin",
        "special_training",
        "special_skills",
        "job_links",
        "work_preferences",
    ]

    first_name = forms.CharField(max_length=101)
    last_name = forms.CharField(max_length=101)
    status = forms.ChoiceField(
        choices=STATUS_CHOICES,
        label="How do you identify?",
        widget=ButtonRadioSelectWidget,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["first_name"].initial = self.instance.user.first_name
        self.fields["last_name"].initial = self.instance.user.last_name
        # Status is chosen once, at signup
        self.signing_up = not self.instance.is_onboarded
        if not self.signing_up:
            del self.fields["status"]
        for name in self.VETERAN_FIELDS:
            self.fields[name].required = False
        for name in ("wants_resume_job_search", "wants_boot_camp"):
            self.fields[name].required = False

    @property
    def personal_fields(self):
        return [self[name] for name in self.PERSONAL_FIELDS]

    @property
    def shows_veteran_section(self):
        """Signup always renders the veteran fields, hidden until status is chosen,
        because the client may switch to veteran. The update page can't change
        status, so a non-veteran there gets no DD214 input at all."""
        return self.signing_up or self.current_status in self.VETERAN_STATUSES

    @property
    def current_status(self):
        """The status the page should start from, for the show/hide section"""
        if self.signing_up:
            return self["status"].value() or ""
        instance = self.instance
        if instance.is_formerly_incarcerated:
            return (
                "both" if instance.is_veteran is not False else "formerly_incarcerated"
            )
        return "veteran" if instance.is_veteran is not False else ""

    class Meta:
        model = Profile
        fields = [
            "first_name",
            "last_name",
            "city",
            "state",
            "phone",
            "linkedin",
            "special_training",
            "special_skills",
            "job_links",
            "work_preferences",
            "service_branch",
            "military_specialiaty",
            "years_of_service",
            "rank_at_separation",
            "resume",
            "service_doc",
            "wants_resume_job_search",
            "wants_boot_camp",
        ]

        labels = {
            "phone": "Phone Number",
            "linkedin": "LinkedIn",
            "service_doc": (
                "DD214 or other service documentation REDACT SSN BEFORE UPLOADING"
            ),
            "wants_resume_job_search": "Resume & job search",
            "wants_boot_camp": "Coding boot camp",
        }
        widgets = {
            "special_training": forms.Textarea(
                attrs={
                    "rows": 3,
                    "class": "form-control",
                    "placeholder": (
                        "Please list any special training or certifications that "
                        "you have or are working towards."
                    ),
                }
            ),
            "location": forms.TextInput(
                attrs={"placeholder": "Please enter your city and state."}
            ),
            "special_skills": forms.Textarea(
                attrs={
                    "rows": 3,
                    "class": "form-control",
                    "placeholder": "Please list any special skills or qualifications.",
                }
            ),
            "job_links": forms.Textarea(
                attrs={
                    "rows": 3,
                    "class": "form-control",
                    "placeholder": (
                        "Please list links to 2-3 job posts that interest you."
                    ),
                }
            ),
            "work_preferences": forms.Textarea(
                attrs={
                    "rows": 3,
                    "class": "form-control",
                    "placeholder": (
                        "Please list any preferences you have for your next job "
                        "(e.g. location, industry, hours, level, etc.)."
                    ),
                }
            ),
        }

    def clean(self):
        cleaned_data = super().clean()
        if not self.signing_up or "status" not in cleaned_data:
            return cleaned_data
        if not (
            cleaned_data.get("wants_resume_job_search")
            or cleaned_data.get("wants_boot_camp")
        ):
            self.add_error("wants_resume_job_search", "Choose at least one service.")
        if cleaned_data["status"] in self.VETERAN_STATUSES:
            for name in self.VETERAN_FIELDS:
                if cleaned_data.get(name) in (None, ""):
                    self.add_error(name, self.fields[name].error_messages["required"])
        return cleaned_data

    def save(self, commit: bool = ...) -> Any:
        if self.signing_up:
            status = self.cleaned_data["status"]
            self.instance.is_veteran = status in self.VETERAN_STATUSES
            self.instance.is_formerly_incarcerated = (
                status in self.FORMERLY_INCARCERATED_STATUSES
            )
            if not self.instance.is_veteran:
                # No veteran details or DD214 for people who aren't veterans
                for name in self.VETERAN_FIELDS:
                    field = self.instance._meta.get_field(name)
                    setattr(self.instance, name, None if field.null else "")
        instance = super().save(commit)
        instance.user.first_name = self.cleaned_data["first_name"]
        instance.user.last_name = self.cleaned_data["last_name"]
        instance.user.save()
        return instance


class VeteranProfileForm(forms.ModelForm):
    use_required_attribute = False

    class Meta:
        model = VeteranProfile
        fields = [
            "service_branch",
            "military_specialiaty",
            "years_of_service",
            "rank_at_separation",
        ]


class UploadResumeForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ["resume"]


class UploadServiceDocForm(forms.ModelForm):
    class Meta:
        model = VeteranProfile
        fields = ["service_doc"]


class ProfileServicePackageForm(forms.ModelForm):
    use_required_attribute = False

    class Meta:
        model = Profile
        fields = ["service_package"]
        widgets = {"service_package": ButtonRadioSelectWidget}


class VeteranStatusUpdateForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ["veteran_verified", "is_veteran"]


class CommentForm(BotCheckForm, forms.ModelForm):
    name = forms.CharField(max_length=200)
    email = forms.EmailField()
    comment = forms.CharField(widget=forms.Textarea)

    field_order = ["name", "email", "comment", "website"]

    class Meta:
        model = Comment
        fields = ["name", "email", "comment"]
