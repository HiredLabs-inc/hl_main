"""Nullable string fields become blank strings, empty by default."""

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
    ]
