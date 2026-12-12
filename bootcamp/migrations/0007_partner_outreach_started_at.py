from django.db import migrations, models
from django.utils import timezone


def start_enabled(apps, schema_editor):
    """Sessions with outreach already on start it now, since none was sent."""
    BootCampSession = apps.get_model("bootcamp", "BootCampSession")
    BootCampSession.objects.filter(
        partner_outreach_enabled=True, partner_outreach_started_at__isnull=True
    ).update(partner_outreach_started_at=timezone.now())


class Migration(migrations.Migration):
    dependencies = [("bootcamp", "0006_seed_applicant_copy")]

    operations = [
        migrations.AddField(
            model_name="bootcampsession",
            name="partner_outreach_started_at",
            field=models.DateTimeField(blank=True, editable=False, null=True),
        ),
        migrations.RunPython(start_enabled, migrations.RunPython.noop),
    ]
