from django.contrib.auth.management import create_permissions
from django.db import migrations, models


def give_staff_manage_sessions(apps, schema_editor):
    """Current staff get bootcamp.manage_sessions, until a Staff group holds it."""
    app_config = apps.get_app_config("bootcamp")
    app_config.models_module = True
    create_permissions(app_config, apps=apps, verbosity=0)
    app_config.models_module = None

    Permission = apps.get_model("auth", "Permission")
    User = apps.get_model("auth", "User")
    permission = Permission.objects.get(
        codename="manage_sessions", content_type__app_label="bootcamp"
    )
    for user in User.objects.filter(is_staff=True, is_active=True):
        user.user_permissions.add(permission)


class Migration(migrations.Migration):
    dependencies = [
        ("auth", "0012_alter_user_first_name_max_length"),
        ("contenttypes", "0002_remove_content_type_name"),
        ("bootcamp", "0008_seed_partner_copy"),
    ]

    operations = [
        migrations.AddField(
            model_name="bootcampsession",
            name="invite_sequence",
            field=models.PositiveIntegerField(default=0, editable=False),
        ),
        migrations.RunPython(give_staff_manage_sessions, migrations.RunPython.noop),
    ]
