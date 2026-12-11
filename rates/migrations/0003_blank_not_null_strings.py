"""Nullable string fields become blank strings, empty by default."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("rates", "0002_nulls_to_blank"),
    ]

    operations = [
        migrations.AlterField(
            model_name="country",
            name="hdi",
            field=models.CharField(
                blank=True,
                choices=[
                    ("VERY HIGH", "VERY HIGH"),
                    ("HIGH", "HIGH"),
                    ("MEDIUM", "MEDIUM"),
                    ("LOW", "LOW"),
                ],
                default="",
                max_length=10,
            ),
        ),
        migrations.AlterField(
            model_name="country",
            name="zone",
            field=models.CharField(
                blank=True,
                choices=[
                    ("A", "A"),
                    ("B", "B"),
                    ("C", "C"),
                    ("D", "D"),
                    ("E", "E"),
                    ("F", "F"),
                ],
                default="",
                max_length=1,
            ),
        ),
    ]
