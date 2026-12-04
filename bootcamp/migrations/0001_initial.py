"""IDEA-012 §3.1: BootCampSession and BootCampSeat, moved from userprofile.
State only: the tables keep their userprofile_ names, so no data moves. Their
content types move too, so admin history and permissions follow them."""

import django.db.models.deletion
from django.db import migrations, models

MODELS = ["bootcampsession", "bootcampseat"]


def move_content_types(apps, schema_editor):
    ContentType = apps.get_model("contenttypes", "ContentType")
    if ContentType.objects.filter(app_label="bootcamp", model__in=MODELS).exists():
        return
    ContentType.objects.filter(app_label="userprofile", model__in=MODELS).update(
        app_label="bootcamp"
    )


def unmove_content_types(apps, schema_editor):
    ContentType = apps.get_model("contenttypes", "ContentType")
    if ContentType.objects.filter(app_label="userprofile", model__in=MODELS).exists():
        return
    ContentType.objects.filter(app_label="bootcamp", model__in=MODELS).update(
        app_label="userprofile"
    )


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("contenttypes", "0002_remove_content_type_name"),
        ("pipeline", "0008_intake_formerly_incarcerated_step"),
        ("userprofile", "0028_move_bootcamp_sessions"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.CreateModel(
                    name="BootCampSession",
                    fields=[
                        (
                            "id",
                            models.BigAutoField(
                                auto_created=True,
                                primary_key=True,
                                serialize=False,
                                verbose_name="ID",
                            ),
                        ),
                        ("start_date", models.DateField()),
                        ("created_at", models.DateTimeField(auto_now_add=True)),
                    ],
                    options={
                        "db_table": "userprofile_bootcampsession",
                        "ordering": ["start_date"],
                    },
                ),
                migrations.CreateModel(
                    name="BootCampSeat",
                    fields=[
                        (
                            "id",
                            models.BigAutoField(
                                auto_created=True,
                                primary_key=True,
                                serialize=False,
                                verbose_name="ID",
                            ),
                        ),
                        ("created_at", models.DateTimeField(auto_now_add=True)),
                        (
                            "enrollment",
                            models.OneToOneField(
                                on_delete=django.db.models.deletion.CASCADE,
                                related_name="bootcamp_seat",
                                to="pipeline.enrollment",
                            ),
                        ),
                        (
                            "session",
                            models.ForeignKey(
                                on_delete=django.db.models.deletion.PROTECT,
                                related_name="seats",
                                to="bootcamp.bootcampsession",
                            ),
                        ),
                    ],
                    options={"db_table": "userprofile_bootcampseat"},
                ),
                migrations.AddField(
                    model_name="bootcampsession",
                    name="enrollments",
                    field=models.ManyToManyField(
                        blank=True,
                        related_name="bootcamp_sessions",
                        through="bootcamp.BootCampSeat",
                        to="pipeline.enrollment",
                    ),
                ),
            ],
            database_operations=[],
        ),
        migrations.RunPython(move_content_types, unmove_content_types),
    ]
