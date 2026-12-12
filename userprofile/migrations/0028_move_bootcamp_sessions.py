"""Move BootCampSession and BootCampSeat to the bootcamp app, in state only."""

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
