"""Nullable string fields become blank strings, empty by default."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("cold_apply", "0006_nulls_to_blank"),
    ]

    operations = [
        migrations.AlterField(
            model_name="job",
            name="application_link",
            field=models.URLField(blank=True, default="", max_length=500),
        ),
        migrations.AlterField(
            model_name="job",
            name="status_reason",
            field=models.CharField(
                blank=True,
                choices=[
                    ("In Progress", "In Progress"),
                    ("Employer Closed", "Employer Closed"),
                    ("Admin Rejected", "Admin Rejected"),
                    ("Candidate Rejected", "Candidate Rejected"),
                    ("Cycle Complete", "Cycle Complete"),
                ],
                default="",
                max_length=100,
            ),
        ),
    ]
