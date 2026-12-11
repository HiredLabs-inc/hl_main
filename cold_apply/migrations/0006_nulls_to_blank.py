"""Set NULLs in nullable string fields to "", before the next migration makes
them NOT NULL. A separate migration, because Postgres won't alter a table with
pending trigger events from the update in the same transaction."""

from django.db import migrations

FIELDS = {
    ("cold_apply", "Job"): ["status_reason", "application_link"],
}


def nulls_to_blank(apps, schema_editor):
    for (app, name), fields in FIELDS.items():
        model = apps.get_model(app, name)
        for field in fields:
            model.objects.filter(**{f"{field}__isnull": True}).update(**{field: ""})


class Migration(migrations.Migration):
    dependencies = [
        ("cold_apply", "0005_reference_data_owner_and_protect"),
    ]

    operations = [
        migrations.RunPython(nulls_to_blank, migrations.RunPython.noop),
    ]
