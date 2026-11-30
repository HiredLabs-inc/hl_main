"""IDEA-011: self-identified status and opted-in services on Profile.

Adds the new fields and the review_formerly_incarcerated_status permission, and
gives it to the Veteran reviewers group (same program admins, design §7). The
bootcamp answer is copied and the old column removed in 0027.
"""

from django.contrib.auth.management import create_permissions
from django.db import migrations, models

VETERAN_REVIEWERS_GROUP = "Veteran reviewers"


def grant_status_review(apps, schema_editor):
    # Permissions are normally created after all migrations run; create them now
    app_config = apps.get_app_config("userprofile")
    app_config.models_module = True
    create_permissions(app_config, apps=apps, verbosity=0)
    app_config.models_module = None

    Group = apps.get_model("auth", "Group")
    Permission = apps.get_model("auth", "Permission")
    permission = Permission.objects.get(
        codename="review_formerly_incarcerated_status",
        content_type__app_label="userprofile",
    )
    group, _ = Group.objects.get_or_create(name=VETERAN_REVIEWERS_GROUP)
    group.permissions.add(permission)


def revoke_status_review(apps, schema_editor):
    Permission = apps.get_model("auth", "Permission")
    Permission.objects.filter(
        codename="review_formerly_incarcerated_status",
        content_type__app_label="userprofile",
    ).delete()


def copy_bootcamp_to_wants(apps, schema_editor):
    Profile = apps.get_model("userprofile", "Profile")
    Profile.objects.filter(bootcamp=True).update(wants_boot_camp=True)


def copy_wants_to_bootcamp(apps, schema_editor):
    Profile = apps.get_model("userprofile", "Profile")
    Profile.objects.filter(wants_boot_camp=True).update(bootcamp=True)


class Migration(migrations.Migration):
    dependencies = [
        ("auth", "0012_alter_user_first_name_max_length"),
        ("contenttypes", "0002_remove_content_type_name"),
        ("userprofile", "0025_service_branch_default_none"),
    ]

    operations = [
        migrations.AlterModelOptions(
            name="profile",
            options={
                "permissions": [
                    (
                        "review_veteran_status",
                        "Can review veteran status and open service documents",
                    ),
                    (
                        "review_formerly_incarcerated_status",
                        "Can verify formerly incarcerated status",
                    ),
                ]
            },
        ),
        migrations.AddField(
            model_name="profile",
            name="is_formerly_incarcerated",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="profile",
            name="formerly_incarcerated_verified",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="profile",
            name="wants_resume_job_search",
            field=models.BooleanField(default=False),
        ),
        migrations.AddField(
            model_name="profile",
            name="wants_boot_camp",
            field=models.BooleanField(default=False),
        ),
        migrations.RunPython(copy_bootcamp_to_wants, copy_wants_to_bootcamp),
        migrations.RunPython(grant_status_review, revoke_status_review),
    ]
