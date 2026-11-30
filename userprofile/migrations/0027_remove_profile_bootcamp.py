"""IDEA-011: bootcamp is replaced by wants_boot_camp (copied in 0026)."""
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("userprofile", "0026_status_and_services"),
    ]

    operations = [
        migrations.RemoveField(
            model_name="profile",
            name="bootcamp",
        ),
    ]
