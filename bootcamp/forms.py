from datetime import timedelta

from django import forms

from .models import BootCampSession

# Six weeks of Tuesday and Thursday classes end on the sixth week's Thursday
DEFAULT_LENGTH = timedelta(days=37)


class SessionForm(forms.ModelForm):
    """A session's details and switches (design §3.2). A blank end date is
    filled in as start date + 37 days."""

    class Meta:
        model = BootCampSession
        fields = [
            "start_date",
            "end_date",
            "class_days",
            "class_start_time",
            "class_end_time",
            "meeting_url",
            "location_note",
            "instructor",
            "flyer",
            "applicant_emails_enabled",
            "partner_outreach_enabled",
        ]
        help_texts = {
            "end_date": "Leave blank for six weeks: the start date + 37 days.",
            "class_days": "Two-letter days separated by commas, such as TU,TH.",
            "applicant_emails_enabled": (
                "Needs the end date, class times and Zoom link."
            ),
            "partner_outreach_enabled": "Needs the flyer.",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if "instructor" in self.fields:
            self.fields["instructor"].queryset = self.fields[
                "instructor"
            ].queryset.filter(is_staff=True, is_active=True)

    def clean(self):
        data = super().clean()
        if data.get("start_date") and not data.get("end_date"):
            data["end_date"] = data["start_date"] + DEFAULT_LENGTH
            self.instance.end_date = data["end_date"]
        return data
