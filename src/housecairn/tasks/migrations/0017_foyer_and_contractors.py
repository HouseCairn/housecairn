"""Taking a task in charge, the day of an appointment and the verdict on a contractor (docs/adr/0110)."""

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("tasks", "0016_papers_of_items_and_homes"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="contractor",
            name="standing",
            field=models.CharField(
                blank=True,
                choices=[("call_back", "Call again"), ("avoid", "Avoid")],
                default="",
                max_length=10,
                verbose_name="verdict",
            ),
        ),
        migrations.AddField(
            model_name="occurrence",
            name="appointment_on",
            field=models.DateField(blank=True, null=True, verbose_name="appointment on"),
        ),
        migrations.AddField(
            model_name="occurrence",
            name="taken_by",
            field=models.ForeignKey(
                blank=True,
                editable=False,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="+",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
    ]
