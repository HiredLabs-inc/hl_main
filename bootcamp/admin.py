from django.contrib import admin
from django.db.models import Count
from django.utils.html import escape, format_html, format_html_join

from . import touchpoints
from .applicant_forms import answer_text
from .forms import SessionForm
from .models import (
    FORM_PLACEHOLDERS,
    BootCampAutomation,
    BootCampSession,
    EmailTemplate,
    FormRequest,
    FormTemplate,
    Message,
    Question,
)
from .rendering import render

SAMPLE_UNSUBSCRIBE_URL = "https://hiredlabs.org/bootcamp/partners/unsubscribe/sample/"


@admin.register(BootCampSession)
class BootCampSessionAdmin(admin.ModelAdmin):
    form = SessionForm
    list_display = (
        "start_date",
        "end_date",
        "seat_count",
        "applicant_emails_enabled",
        "partner_outreach_enabled",
    )
    ordering = ("-start_date",)

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(seat_total=Count("seats"))

    @admin.display(description="Seats", ordering="seat_total")
    def seat_count(self, obj):
        return obj.seat_total


def preview(template: EmailTemplate):
    """The template rendered with sample values, as the email would look"""
    touchpoint = template.touchpoint
    values = {
        name: touchpoints.SAMPLE_VALUES.get(name, "") for name in template.placeholders
    }
    return render(
        template.subject,
        template.body,
        values,
        partner=touchpoint is not None and touchpoint.audience == touchpoints.PARTNER,
        unsubscribe_url=SAMPLE_UNSUBSCRIBE_URL,
    )


@admin.register(EmailTemplate)
class EmailTemplateAdmin(admin.ModelAdmin):
    """Staff edit the wording; every save is in the admin log with the old
    subject and body, so a change can be undone by hand"""

    list_display = ("label", "subject", "updated_by", "updated_at")
    search_fields = ("key", "subject", "body")
    readonly_fields = ("allowed_placeholders", "preview", "updated_by", "updated_at")

    def get_fields(self, request, obj=None):
        fields = ["key", "subject", "body", "allowed_placeholders"]
        if obj is not None:
            fields += ["preview", "updated_by", "updated_at"]
        return fields

    def get_readonly_fields(self, request, obj=None):
        if obj is not None:
            return ("key",) + self.readonly_fields
        return self.readonly_fields

    def formfield_for_choice_field(self, db_field, request, **kwargs):
        if db_field.name == "key":
            taken = set(EmailTemplate.objects.values_list("key", flat=True))
            kwargs["choices"] = [
                choice for choice in touchpoints.CHOICES if choice[0] not in taken
            ]
        return super().formfield_for_choice_field(db_field, request, **kwargs)

    def has_add_permission(self, request):
        return super().has_add_permission(
            request
        ) and EmailTemplate.objects.count() < len(touchpoints.TOUCHPOINTS)

    def has_delete_permission(self, request, obj=None):
        # Every touchpoint always has copy
        return False

    @admin.display(description="Touchpoint", ordering="key")
    def label(self, obj):
        return str(obj)

    @admin.display(description="Placeholders you can use")
    def allowed_placeholders(self, obj):
        names = obj.placeholders if obj and obj.pk else ()
        if not names:
            return "Choose the touchpoint and save to see its placeholders."
        return format_html(
            "{}<br>Write {{{{ and }}}} for a literal brace.",
            ", ".join(f"{{{name}}}" for name in names),
        )

    @admin.display(description="Preview with sample values")
    def preview(self, obj):
        email = preview(obj)
        return format_html(
            '<p><strong>Subject:</strong> {}</p><iframe srcdoc="{}" sandbox '
            'style="width:100%;max-width:700px;height:420px;border:1px solid #ccc;">'
            "</iframe><details><summary>Plain text version</summary>"
            '<pre style="white-space:pre-wrap;">{}</pre></details>',
            email.subject,
            # The rendered HTML is marked safe, so format_html wouldn't escape it
            # and its quotes would end the srcdoc attribute
            escape(email.html),
            email.text,
        )

    def save_model(self, request, obj, form, change):
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)

    def construct_change_message(self, request, form, formsets, add=False):
        if add or not form.changed_data:
            return super().construct_change_message(request, form, formsets, add)
        before = [
            f"{field} was: {form.initial.get(field, '')}"
            for field in ("subject", "body")
            if field in form.changed_data
        ]
        return f"Changed {', '.join(form.changed_data)}.\n\n" + "\n\n".join(before)


@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ("touchpoint", "enrollment", "session", "sent_at", "sent_by")
    list_filter = ("touchpoint", "session")
    list_select_related = (
        "enrollment__person",
        "enrollment__lead",
        "session",
        "sent_by",
    )
    date_hierarchy = "sent_at"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(BootCampAutomation)
class BootCampAutomationAdmin(admin.ModelAdmin):
    list_display = ("enrollment", "paused", "reason", "paused_by", "paused_at")
    list_filter = ("paused",)
    raw_id_fields = ("enrollment",)
    readonly_fields = ("paused_by", "paused_at")


class QuestionInline(admin.StackedInline):
    model = Question
    extra = 0
    fields = (
        ("order", "kind", "required"),
        "text",
        "help_text",
        ("choices", "allow_other"),
        ("scale_min", "scale_max", "scale_min_label", "scale_max_label"),
        "expected",
    )


@admin.register(FormTemplate)
class FormTemplateAdmin(admin.ModelAdmin):
    """Staff edit the questions. Answers already given keep the question text
    they were asked with."""

    list_display = ("title", "kind", "active", "question_count", "request_count")
    list_filter = ("kind", "active")
    inlines = [QuestionInline]
    readonly_fields = ("allowed_placeholders",)
    fields = ("kind", "title", "intro", "active", "allowed_placeholders")

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .annotate(
                question_total=Count("questions", distinct=True),
                request_total=Count("requests", distinct=True),
            )
        )

    @admin.display(description="Questions", ordering="question_total")
    def question_count(self, obj):
        return obj.question_total

    @admin.display(description="Sent", ordering="request_total")
    def request_count(self, obj):
        return obj.request_total

    @admin.display(description="Placeholders you can use")
    def allowed_placeholders(self, obj):
        return format_html(
            "{}<br>In the title, intro and questions. Write {{{{ and }}}} for a "
            "literal brace.",
            ", ".join(f"{{{name}}}" for name in FORM_PLACEHOLDERS),
        )

    def has_delete_permission(self, request, obj=None):
        # Sent forms keep their template; make it inactive instead
        if obj is not None and obj.requests.exists():
            return False
        return super().has_delete_permission(request, obj)


@admin.register(FormRequest)
class FormRequestAdmin(admin.ModelAdmin):
    """Read only: staff reopen and resend from the person panel"""

    list_display = (
        "enrollment",
        "kind",
        "session",
        "sent_at",
        "submitted_at",
        "flagged",
    )
    list_filter = ("kind", "session", ("submitted_at", admin.EmptyFieldListFilter))
    list_select_related = ("enrollment__person", "session", "response")
    search_fields = ("enrollment__person__email", "enrollment__person__first_name")
    fields = (
        "enrollment",
        "kind",
        "session",
        "template",
        "created_at",
        "sent_at",
        "submitted_at",
        "answers",
    )
    readonly_fields = fields

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    @admin.display(boolean=True, description="Check")
    def flagged(self, obj):
        response = getattr(obj, "response", None)
        return response.flagged if response else None

    @admin.display(description="Answers")
    def answers(self, obj):
        response = getattr(obj, "response", None)
        if response is None:
            return "Not submitted."
        return format_html(
            "<ol>{}</ol>",
            format_html_join(
                "",
                "<li><strong>{}</strong><br>{}</li>",
                (
                    (item["question_text"], answer_text(item))
                    for item in response.answers
                ),
            ),
        )
