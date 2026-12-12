from dataclasses import dataclass
from datetime import timedelta

from django import forms

from .models import BootCampSession, Question
from .rendering import fill

# Six weeks of Tuesday and Thursday classes end on the sixth week's Thursday
DEFAULT_LENGTH = timedelta(days=37)


class SessionForm(forms.ModelForm):
    """A session's details and switches; a blank end date becomes start + 37 days."""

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


class StaffSessionForm(SessionForm):
    """SessionForm for the staff session pages, with date and time pickers."""

    INPUT_TYPES = {
        "start_date": "date",
        "end_date": "date",
        "class_start_time": "time",
        "class_end_time": "time",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if name in self.INPUT_TYPES:
                field.widget.input_type = self.INPUT_TYPES[name]
                if self.INPUT_TYPES[name] == "date":
                    field.widget.format = "%Y-%m-%d"
                else:
                    field.widget.format = "%H:%M"
            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs["class"] = (
                    "rounded border-hl-line text-hl-blue focus:ring-hl-blue"
                )
            elif not isinstance(field.widget, forms.ClearableFileInput):
                field.widget.attrs["class"] = "staff-field w-full"
        self.fields["location_note"].widget.attrs["rows"] = 2


OTHER = "__other__"
REQUIRED = "Please answer this question."


@dataclass
class Row:
    """One question as the form page shows it."""

    question: Question
    field: forms.BoundField
    other: forms.BoundField = None

    @property
    def grouped(self) -> bool:
        """Radios or checkboxes, shown in a fieldset."""
        return self.question.kind in Question.CHOICE_KINDS + (Question.Kind.SCALE,)


def _field(question: Question, label: str, help_text: str):
    common = {
        "label": label,
        "help_text": help_text,
        "required": question.required,
        "error_messages": {"required": REQUIRED},
    }
    kind = question.kind
    if kind == Question.Kind.SHORT:
        return forms.CharField(max_length=500, **common)
    if kind == Question.Kind.PARAGRAPH:
        return forms.CharField(
            max_length=5000, widget=forms.Textarea(attrs={"rows": 4}), **common
        )
    if kind == Question.Kind.SCALE:
        return forms.TypedChoiceField(
            coerce=int,
            choices=[
                (n, str(n)) for n in range(question.scale_min, question.scale_max + 1)
            ],
            widget=forms.RadioSelect(attrs={"class": "peer sr-only"}),
            **common,
        )
    choices = [(choice, choice) for choice in question.choice_list]
    if question.allow_other:
        choices.append((OTHER, Question.OTHER))
    if kind == Question.Kind.CHOICES:
        return forms.MultipleChoiceField(
            choices=choices, widget=forms.CheckboxSelectMultiple, **common
        )
    return forms.ChoiceField(choices=choices, widget=forms.RadioSelect, **common)


class ResponseForm(forms.Form):
    """A form template's questions, with placeholders filled from values.

    A choice question with allow_other gets an Other text box, required when
    Other is chosen.
    """

    def __init__(self, questions, values, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.questions = list(questions)
        for question in self.questions:
            name = f"q{question.pk}"
            self.fields[name] = _field(
                question, fill(question.text, values), fill(question.help_text, values)
            )
            if question.kind in Question.CHOICE_KINDS and question.allow_other:
                self.fields[name + "_other"] = forms.CharField(
                    label="Other", max_length=500, required=False
                )

    @property
    def rows(self) -> list:
        return [
            Row(
                question,
                self[f"q{question.pk}"],
                self[f"q{question.pk}_other"]
                if f"q{question.pk}_other" in self.fields
                else None,
            )
            for question in self.questions
        ]

    def clean(self):
        data = super().clean()
        for question in self.questions:
            name = f"q{question.pk}"
            chosen = data.get(name)
            picked_other = chosen == OTHER or (
                isinstance(chosen, list) and OTHER in chosen
            )
            if picked_other and not data.get(name + "_other", "").strip():
                self.add_error(name + "_other", "Tell us more about your answer.")
        return data

    def answers(self) -> list:
        """The answers, each with its question's text as it was asked.

        Returns:
            [{question_id, question_text, answer, other_text}]
        """
        result = []
        for question in self.questions:
            name = f"q{question.pk}"
            answer = self.cleaned_data.get(name)
            if answer is None:
                answer = ""
            other_text = ""
            if answer == OTHER or (isinstance(answer, list) and OTHER in answer):
                other_text = self.cleaned_data.get(name + "_other", "").strip()
                answer = (
                    [Question.OTHER if a == OTHER else a for a in answer]
                    if isinstance(answer, list)
                    else Question.OTHER
                )
            result.append(
                {
                    "question_id": question.pk,
                    "question_text": self.fields[name].label,
                    "answer": answer,
                    "other_text": other_text,
                }
            )
        return result

    def flagged(self, answers) -> bool:
        """Whether an answered question's answer isn't its expected one."""
        return any(
            question.flags(item["answer"])
            for question, item in zip(self.questions, answers, strict=True)
            if item["answer"] not in ("", [])
        )
