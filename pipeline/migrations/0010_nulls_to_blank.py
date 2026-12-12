"""Set NULLs in nullable string fields to "", before the next migration makes
them NOT NULL. A separate migration, because Postgres won't alter a table with
pending trigger events from the update in the same transaction."""

from django.db import migrations

FIELDS = {
    ("pipeline", "Step"): ["applies_to"],
}


def nulls_to_blank(apps, schema_editor):
    for (app, name), fields in FIELDS.items():
        model = apps.get_model(app, name)
        for field in fields:
            model.objects.filter(**{f"{field}__isnull": True}).update(**{field: ""})


class Migration(migrations.Migration):
    dependencies = [
        ("pipeline", "0009_activity_form_kind"),
        # These create Steps from a model state where applies_to may be NULL
        ("bootcamp", "0009_invite_sequence_and_staff_permission"),
        ("hlagents", "0014_provider_models"),
    ]

    operations = [
        migrations.RunPython(nulls_to_blank, migrations.RunPython.noop),
    ]
