"""Set NULLs in nullable string fields to "", before the next migration makes
them NOT NULL. A separate migration, because Postgres won't alter a table with
pending trigger events from the update in the same transaction."""

from django.db import migrations

FIELDS = {
    ("userprofile", "Profile"): [
        "special_training",
        "special_skills",
        "job_links",
        "work_preferences",
        "service_branch",
        "military_specialiaty",
        "rank_at_separation",
    ],
    ("userprofile", "VeteranProfile"): [
        "service_branch",
        "military_specialiaty",
        "rank_at_separation",
    ],
}


def nulls_to_blank(apps, schema_editor):
    for (app, name), fields in FIELDS.items():
        model = apps.get_model(app, name)
        for field in fields:
            model.objects.filter(**{f"{field}__isnull": True}).update(**{field: ""})


class Migration(migrations.Migration):
    dependencies = [
        ("userprofile", "0028_move_bootcamp_sessions"),
    ]

    operations = [
        migrations.RunPython(nulls_to_blank, migrations.RunPython.noop),
    ]
