from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from .models import ActivityEvent, SlaMilestone, SlaTargetRevision


AT_RISK_FRACTION = 0.20
AT_RISK_MINIMUM = timedelta(minutes=15)


def configured_sla_targets():
    """Return validated durations from the central Django setting (seconds)."""
    targets = settings.OPSDESK_SLA_TARGETS
    expected = {"LOW", "MEDIUM", "HIGH", "CRITICAL"}
    if not isinstance(targets, dict) or set(targets) != expected:
        raise ValueError("OPSDESK_SLA_TARGETS must define exactly the four incident priorities.")

    normalized = {}
    for priority in expected:
        pair = targets[priority]
        if not isinstance(pair, dict) or set(pair) != {"response_seconds", "resolution_seconds"}:
            raise ValueError(f"OPSDESK_SLA_TARGETS[{priority}] must define response_seconds and resolution_seconds.")
        durations = {}
        for key, value in pair.items():
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise ValueError(f"OPSDESK_SLA_TARGETS[{priority}][{key}] must be a positive integer.")
            durations[key] = value
        normalized[priority] = durations
    return normalized


def _milestone_snapshot(milestones):
    by_kind = {milestone.kind.lower(): milestone for milestone in milestones}
    return {
        kind: {
            "target_seconds": milestone.target_seconds,
            "deadline": milestone.deadline.isoformat(),
        }
        for kind, milestone in by_kind.items()
    }


def initialize_sla(incident, actor):
    """Create initial immutable target history and the two unique milestone rows."""
    targets = configured_sla_targets()[incident.priority]
    response = SlaMilestone.objects.create(
        incident=incident,
        kind=SlaMilestone.Kind.RESPONSE,
        target_seconds=targets["response_seconds"],
        deadline=incident.created_at + timedelta(seconds=targets["response_seconds"]),
    )
    resolution = SlaMilestone.objects.create(
        incident=incident,
        kind=SlaMilestone.Kind.RESOLUTION,
        target_seconds=targets["resolution_seconds"],
        deadline=incident.created_at + timedelta(seconds=targets["resolution_seconds"]),
    )
    SlaTargetRevision.objects.create(
        incident=incident,
        actor=actor,
        kind=SlaTargetRevision.Kind.INITIAL,
        new_priority=incident.priority,
        new_targets=_milestone_snapshot((response, resolution)),
    )


def ensure_sla_records(incident):
    """Backfill legacy or directly-created incidents while holding their row lock."""
    milestones = list(SlaMilestone.objects.select_for_update().filter(incident=incident))
    if not milestones:
        initialize_sla(incident, incident.reporter)
        return

    existing_kinds = {milestone.kind for milestone in milestones}
    configured = configured_sla_targets()[incident.priority]
    for kind, duration_key in (
        (SlaMilestone.Kind.RESPONSE, "response_seconds"),
        (SlaMilestone.Kind.RESOLUTION, "resolution_seconds"),
    ):
        if kind in existing_kinds:
            continue
        seconds = configured[duration_key]
        milestones.append(
            SlaMilestone.objects.create(
                incident=incident,
                kind=kind,
                target_seconds=seconds,
                deadline=incident.created_at + timedelta(seconds=seconds),
            )
        )

    if not SlaTargetRevision.objects.filter(incident=incident).exists():
        SlaTargetRevision.objects.create(
            incident=incident,
            actor=incident.reporter,
            kind=SlaTargetRevision.Kind.INITIAL,
            new_priority=incident.priority,
            new_targets=_milestone_snapshot(milestones),
        )


def materialize_overdue(incident, now):
    """Persist deadline breaches once; callers hold the incident row lock."""
    milestones = list(
        SlaMilestone.objects.select_for_update().filter(incident=incident).order_by("kind")
    )
    for milestone in milestones:
        if milestone.state == SlaMilestone.State.PENDING and milestone.deadline < now:
            milestone.state = SlaMilestone.State.BREACHED
            milestone.breached_at = milestone.deadline
            milestone.save(update_fields=("state", "breached_at"))
    return milestones


@transaction.atomic
def materialize_overdue_for_incidents(incidents, now=None):
    """Bulk-persist overdue pending outcomes without locking unrelated incidents."""
    if now is None:
        now = timezone.now()
    scoped_ids = incidents.order_by().values("pk")
    # Conditional UPDATE is atomic: concurrent completion/priority updates that
    # already made a milestone terminal cannot be overwritten by this lazy breach.
    return SlaMilestone.objects.filter(
        incident_id__in=scoped_ids,
        state=SlaMilestone.State.PENDING,
        deadline__lt=now,
    ).update(state=SlaMilestone.State.BREACHED, breached_at=F("deadline"))


def complete_milestone(incident, kind, completed_at):
    milestone = SlaMilestone.objects.select_for_update().get(incident=incident, kind=kind)
    if milestone.completed_at is not None:
        return milestone

    if milestone.state == SlaMilestone.State.PENDING:
        if completed_at > milestone.deadline:
            milestone.state = SlaMilestone.State.BREACHED
            milestone.breached_at = milestone.deadline
        else:
            milestone.state = SlaMilestone.State.MET
    milestone.completed_at = completed_at
    milestone.save(update_fields=("state", "breached_at", "completed_at"))
    return milestone


def revise_pending_targets(*, incident, actor, old_priority, new_priority):
    milestones = list(
        SlaMilestone.objects.select_for_update().filter(incident=incident).order_by("kind")
    )
    old_snapshot = _milestone_snapshot(milestones)
    configured = configured_sla_targets()[new_priority]
    for milestone in milestones:
        if milestone.state != SlaMilestone.State.PENDING:
            continue
        duration_key = "response_seconds" if milestone.kind == SlaMilestone.Kind.RESPONSE else "resolution_seconds"
        milestone.target_seconds = configured[duration_key]
        milestone.deadline = incident.created_at + timedelta(seconds=milestone.target_seconds)
        milestone.save(update_fields=("target_seconds", "deadline"))

    new_snapshot = _milestone_snapshot(milestones)
    SlaTargetRevision.objects.create(
        incident=incident,
        actor=actor,
        kind=SlaTargetRevision.Kind.PRIORITY_CHANGE,
        old_priority=old_priority,
        new_priority=new_priority,
        old_targets=old_snapshot,
        new_targets=new_snapshot,
    )
    ActivityEvent.objects.create(
        incident=incident,
        actor=actor,
        action=ActivityEvent.Action.SLA_TARGET_REVISED,
        old_value={"priority": old_priority, "targets": old_snapshot},
        new_value={"priority": new_priority, "targets": new_snapshot},
    )


@transaction.atomic
def get_sla_representation(incident_id, now=None):
    """Return the scoped incident's SLA data and durably materialize overdue states."""
    from .models import Incident

    incident = Incident.objects.select_for_update().get(pk=incident_id)
    if now is None:
        now = timezone.now()
    ensure_sla_records(incident)
    milestones = materialize_overdue(incident, now)
    response = _serialize_milestone(next(item for item in milestones if item.kind == SlaMilestone.Kind.RESPONSE), now)
    resolution = _serialize_milestone(next(item for item in milestones if item.kind == SlaMilestone.Kind.RESOLUTION), now)
    history = list(
        SlaTargetRevision.objects.filter(incident=incident)
        .select_related("actor")
        .values(
            "id", "kind", "actor__username", "old_priority", "new_priority",
            "old_targets", "new_targets", "created_at",
        )
    )
    return {
        "incident": incident.pk,
        "reference": incident.reference,
        "priority": incident.priority,
        "response": response,
        "resolution": resolution,
        "history": [
            {
                "id": revision["id"],
                "kind": revision["kind"],
                "actor": revision["actor__username"],
                "old_priority": revision["old_priority"],
                "new_priority": revision["new_priority"],
                "old_targets": revision["old_targets"],
                "new_targets": revision["new_targets"],
                "created_at": revision["created_at"],
            }
            for revision in history
        ],
    }


def _serialize_milestone(milestone, now):
    if milestone.state != SlaMilestone.State.PENDING:
        state = milestone.state
    else:
        remaining = milestone.deadline - now
        threshold = max(timedelta(seconds=milestone.target_seconds * AT_RISK_FRACTION), AT_RISK_MINIMUM)
        state = "AT_RISK" if remaining <= threshold else SlaMilestone.State.PENDING
    return {
        "target_seconds": milestone.target_seconds,
        "deadline": milestone.deadline,
        "state": state,
        "completed_at": milestone.completed_at,
        "breached_at": milestone.breached_at,
    }
