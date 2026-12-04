"""IDEA-012 §3.1: BootCampSession and BootCampSeat move to the bootcamp app.
State only: the tables stay where they are (bootcamp/0001 takes them over)."""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("userprofile", "0027_remove_profile_bootcamp"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.RemoveField(
                    model_name="bootcampsession", name="enrollments"
                ),
                migrations.DeleteModel(name="BootCampSeat"),
                migrations.DeleteModel(name="BootCampSession"),
            ],
            database_operations=[],
        ),
    ]
