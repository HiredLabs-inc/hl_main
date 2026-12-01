"""IDEA-011: Step.applies_to, and the Intake step that verifies formerly
incarcerated status. It sits between Verify Veteran Status and Triage. Existing
steps get their applies_to keys here; people already past the veteran step are
not moved (design §3.3)."""

from django.db import migrations, models

INTAKE_SLUG = "intake"
VETERAN_REVIEW_PERMISSION = "userprofile.review_veteran_status"
VETERAN_KEY = "veteran"
STATUS_REVIEW_PERMISSION = "userprofile.review_formerly_incarcerated_status"
STATUS_KEY = "formerly_incarcerated"
STATUS_STEP = "Verify Formerly Incarcerated Status"
TRIAGE_STEP = "Triage"


def add_status_step(apps, schema_editor):
    Flow = apps.get_model("pipeline", "Flow")
    Step = apps.get_model("pipeline", "Step")
    intake = Flow.objects.filter(slug=INTAKE_SLUG).first()
    if intake is None:
        return  # fresh database without the seeded flows
    Step.objects.filter(
        phase__flow=intake, required_permission=VETERAN_REVIEW_PERMISSION
    ).update(applies_to=VETERAN_KEY)
    if Step.objects.filter(phase__flow=intake, title=STATUS_STEP).exists():
        return
    triage = Step.objects.filter(phase__flow=intake, title=TRIAGE_STEP).first()
    if triage is None:
        return
    # Insert in front of Triage: take its order and push Triage back one
    status_step = Step.objects.create(
        phase=triage.phase,
        title=STATUS_STEP,
        description="Staff check the formerly incarcerated status. There is no document to review.",
        order=triage.order,
        required_permission=STATUS_REVIEW_PERMISSION,
        applies_to=STATUS_KEY,
    )
    triage.order = triage.order + 1
    triage.save(update_fields=["order"])
    return status_step


def remove_status_step(apps, schema_editor):
    Step = apps.get_model("pipeline", "Step")
    Step.objects.filter(
        title=STATUS_STEP, required_permission=STATUS_REVIEW_PERMISSION
    ).delete()
    Step.objects.filter(applies_to=VETERAN_KEY).update(applies_to="")


class Migration(migrations.Migration):
    dependencies = [
        ("pipeline", "0007_work_lead_flows"),
    ]

    operations = [
        migrations.AddField(
            model_name="step",
            name="applies_to",
            field=models.CharField(blank=True, max_length=50, null=True),
        ),
        migrations.RunPython(add_status_step, remove_status_step),
    ]
