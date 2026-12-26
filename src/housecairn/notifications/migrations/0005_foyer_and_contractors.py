"""The weekly recap of what is late and the reminder to book an appointment (docs/adr/0110)."""

from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("notifications", "0004_remove_preference_language"),
    ]

    operations = [
        migrations.AddField(
            model_name="preference",
            name="overdue_recap",
            field=models.BooleanField(
                default=True,
                help_text="One message a week for the tasks more than 14 days late.",
                verbose_name="weekly recap of what is late",
            ),
        ),
        migrations.AlterField(
            model_name="delivery",
            name="kind",
            field=models.CharField(
                choices=[
                    ("reminder", "Reminder"),
                    ("digest", "Daily summary"),
                    ("recap", "Weekly recap of what is late"),
                    ("booking", "Appointment to book"),
                ],
                max_length=10,
            ),
        ),
    ]
