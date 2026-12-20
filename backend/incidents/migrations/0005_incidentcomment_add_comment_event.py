import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("incidents", "0004_alter_activityevent_action_slatargetrevision_and_more"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AlterField(
            model_name="activityevent",
            name="action",
            field=models.CharField(
                choices=[
                    ("STATUS_CHANGED", "Status changed"),
                    ("PRIORITY_CHANGED", "Priority changed"),
                    ("ASSIGNMENT_CHANGED", "Assignment changed"),
                    ("SLA_TARGET_REVISED", "SLA target revised"),
                    ("COMMENT_ADDED", "Comment added"),
                ],
                max_length=24,
            ),
        ),
        migrations.CreateModel(
            name="IncidentComment",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("body", models.TextField()),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "author",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="incident_comments",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "incident",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="comments",
                        to="incidents.incident",
                    ),
                ),
            ],
            options={"ordering": ("created_at", "id")},
        ),
    ]
