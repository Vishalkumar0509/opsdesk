from uuid import uuid4

from django.conf import settings
from django.db import models


def generate_incident_reference():
    return f"OPS-{uuid4().hex[:12].upper()}"


class Incident(models.Model):
    class Priority(models.TextChoices):
        LOW = "LOW", "Low"
        MEDIUM = "MEDIUM", "Medium"
        HIGH = "HIGH", "High"
        CRITICAL = "CRITICAL", "Critical"

    class Status(models.TextChoices):
        NEW = "NEW", "New"
        TRIAGED = "TRIAGED", "Triaged"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        WAITING = "WAITING", "Waiting"
        RESOLVED = "RESOLVED", "Resolved"
        CLOSED = "CLOSED", "Closed"

    reference = models.CharField(
        max_length=16,
        unique=True,
        editable=False,
        default=generate_incident_reference,
    )
    title = models.CharField(max_length=200)
    description = models.TextField()
    category = models.CharField(max_length=100)
    affected_service = models.CharField(max_length=150, blank=True)
    priority = models.CharField(
        max_length=10,
        choices=Priority.choices,
        default=Priority.MEDIUM,
    )
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.NEW,
    )
    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="reported_incidents",
    )
    assigned_responder = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="assigned_incidents",
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at", "-id")

    def __str__(self):
        return f"{self.reference} — {self.title}"


class ActivityEvent(models.Model):
    class Action(models.TextChoices):
        STATUS_CHANGED = "STATUS_CHANGED", "Status changed"
        PRIORITY_CHANGED = "PRIORITY_CHANGED", "Priority changed"
        ASSIGNMENT_CHANGED = "ASSIGNMENT_CHANGED", "Assignment changed"
        SLA_TARGET_REVISED = "SLA_TARGET_REVISED", "SLA target revised"
        COMMENT_ADDED = "COMMENT_ADDED", "Comment added"

    incident = models.ForeignKey(
        Incident,
        on_delete=models.PROTECT,
        related_name="activity_events",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="incident_activity_events",
    )
    action = models.CharField(max_length=24, choices=Action.choices)
    old_value = models.JSONField(null=True)
    new_value = models.JSONField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "id")

    def save(self, *args, **kwargs):
        if self.pk and type(self).objects.filter(pk=self.pk).exists():
            from django.core.exceptions import ValidationError

            raise ValidationError("Activity history is immutable.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        from django.core.exceptions import ValidationError

        raise ValidationError("Activity history is immutable.")

    def __str__(self):
        return f"{self.incident.reference}: {self.get_action_display()}"


class IncidentComment(models.Model):
    incident = models.ForeignKey(
        Incident,
        on_delete=models.PROTECT,
        related_name="comments",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="incident_comments",
    )
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "id")

    def save(self, *args, **kwargs):
        if self.pk and type(self).objects.filter(pk=self.pk).exists():
            from django.core.exceptions import ValidationError

            raise ValidationError("Incident comments are immutable.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        from django.core.exceptions import ValidationError

        raise ValidationError("Incident comments are immutable.")

    def __str__(self):
        return f"{self.incident.reference}: comment by {self.author.username}"


class SlaMilestone(models.Model):
    class Kind(models.TextChoices):
        RESPONSE = "RESPONSE", "Response"
        RESOLUTION = "RESOLUTION", "Resolution"

    class State(models.TextChoices):
        PENDING = "PENDING", "Pending"
        BREACHED = "BREACHED", "Breached"
        MET = "MET", "Met"

    incident = models.ForeignKey(
        Incident,
        on_delete=models.PROTECT,
        related_name="sla_milestones",
    )
    kind = models.CharField(max_length=12, choices=Kind.choices)
    state = models.CharField(max_length=10, choices=State.choices, default=State.PENDING)
    target_seconds = models.PositiveIntegerField()
    deadline = models.DateTimeField()
    breached_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("incident", "kind"), name="unique_incident_sla_milestone")
        ]
        ordering = ("kind", "id")

    def save(self, *args, **kwargs):
        if self.pk:
            previous = type(self).objects.filter(pk=self.pk).first()
            if previous and previous.state in (self.State.MET, self.State.BREACHED):
                breach_completion_only = (
                    previous.state == self.State.BREACHED
                    and previous.completed_at is None
                    and self.completed_at is not None
                    and previous.incident_id == self.incident_id
                    and previous.kind == self.kind
                    and previous.state == self.state
                    and previous.target_seconds == self.target_seconds
                    and previous.deadline == self.deadline
                    and previous.breached_at == self.breached_at
                )
                if not breach_completion_only:
                    from django.core.exceptions import ValidationError

                    raise ValidationError("Completed SLA outcomes and target snapshots are immutable.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        if self.state != self.State.PENDING:
            from django.core.exceptions import ValidationError

            raise ValidationError("Recorded SLA outcomes are immutable.")
        return super().delete(*args, **kwargs)


class SlaTargetRevision(models.Model):
    class Kind(models.TextChoices):
        INITIAL = "INITIAL", "Initial targets"
        PRIORITY_CHANGE = "PRIORITY_CHANGE", "Priority change"

    incident = models.ForeignKey(
        Incident,
        on_delete=models.PROTECT,
        related_name="sla_target_revisions",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="sla_target_revisions",
    )
    kind = models.CharField(max_length=20, choices=Kind.choices)
    old_priority = models.CharField(max_length=10, choices=Incident.Priority.choices, null=True, blank=True)
    new_priority = models.CharField(max_length=10, choices=Incident.Priority.choices)
    old_targets = models.JSONField(null=True, blank=True)
    new_targets = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "id")

    def save(self, *args, **kwargs):
        if self.pk and type(self).objects.filter(pk=self.pk).exists():
            from django.core.exceptions import ValidationError

            raise ValidationError("SLA target history is immutable.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        from django.core.exceptions import ValidationError

        raise ValidationError("SLA target history is immutable.")
