"""Make nullable string fields blank strings, empty by default.

applies_to also gets a database default of "", because older migrations
create Steps without it.
"""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("pipeline", "0010_nulls_to_blank"),
    ]

    operations = [
        migrations.AlterField(
            model_name="step",
            name="applies_to",
            field=models.CharField(blank=True, default="", max_length=50),
        ),
        migrations.RunSQL(
            "ALTER TABLE pipeline_step ALTER COLUMN applies_to SET DEFAULT ''",
            "ALTER TABLE pipeline_step ALTER COLUMN applies_to DROP DEFAULT",
        ),
    ]
