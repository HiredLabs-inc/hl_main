"""Nullable string fields become blank strings, empty by default."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("userprofile", "0029_nulls_to_blank"),
    ]

    operations = [
        migrations.AlterField(
            model_name="profile",
            name="job_links",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AlterField(
            model_name="profile",
            name="military_specialiaty",
            field=models.CharField(blank=True, default="", max_length=200),
        ),
        migrations.AlterField(
            model_name="profile",
            name="rank_at_separation",
            field=models.CharField(blank=True, default="", max_length=200),
        ),
        migrations.AlterField(
            model_name="profile",
            name="service_branch",
            field=models.CharField(
                blank=True,
                choices=[
                    ("ARMY", "US Army"),
                    ("NAVY", "US Navy"),
                    ("AIR_FORCE", "US Air Force"),
                    ("MARINE CORPS", "US Marine Corps"),
                    ("COAST_GUARD", "US Coast Guard"),
                    ("SPACE_FORCE", "Space Force"),
                ],
                default="",
                max_length=200,
            ),
        ),
        migrations.AlterField(
            model_name="profile",
            name="special_skills",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AlterField(
            model_name="profile",
            name="special_training",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AlterField(
            model_name="profile",
            name="work_preferences",
            field=models.TextField(blank=True, default=""),
        ),
        migrations.AlterField(
            model_name="veteranprofile",
            name="military_specialiaty",
            field=models.CharField(blank=True, default="", max_length=200),
        ),
        migrations.AlterField(
            model_name="veteranprofile",
            name="rank_at_separation",
            field=models.CharField(blank=True, default="", max_length=200),
        ),
        migrations.AlterField(
            model_name="veteranprofile",
            name="service_branch",
            field=models.CharField(
                blank=True,
                choices=[
                    ("ARMY", "Army"),
                    ("NAVY", "Navy"),
                    ("AIR_FORCE", "Air Force"),
                    ("MARINES", "Marines"),
                    ("COAST_GUARD", "Coast Guard"),
                    ("SPACE_FORCE", "Space Force"),
                ],
                default="",
                max_length=200,
            ),
        ),
    ]
