from django.db import transaction
from django.utils import timezone

from .models import ActivityEvent, Incident
from .sla import complete_milestone, ensure_sla_records, materialize_overdue, revise_pending_targets


ALLOWED_STATUS_TRANSITIONS = {
    (Incident.Status.NEW, Incident.Status.TRIAGED),
    (Incident.Status.TRIAGED, Incident.Status.IN_PROGRESS),
    (Incident.Status.IN_PROGRESS, Incident.Status.WAITING),
    (Incident.Status.WAITING, Incident.Status.IN_PROGRESS),
    (Incident.Status.IN_PROGRESS, Incident.Status.RESOLVED),
    (Incident.Status.WAITING, Incident.Status.RESOLVED),
    (Incident.Status.RESOLVED, Incident.Status.CLOSED),
    (Incident.Status.RESOLVED, Incident.Status.IN_PROGRESS),
    (Incident.Status.CLOSED, Incident.Status.IN_PROGRESS),
}


class InvalidStatusTransition(Exception):
    pass


@transaction.atomic
def change_incident_field(*, incident_id, actor, field, value, action, describe_value=str):
    incident = Incident.objects.select_for_update().get(pk=incident_id)
    now = timezone.now()
    ensure_sla_records(incident)
    materialize_overdue(incident, now)
    previous = getattr(incident, field)
    if previous == value:
        return incident
    if field == "status" and (previous, value) not in ALLOWED_STATUS_TRANSITIONS:
        raise InvalidStatusTransition(f"Transition from {previous} to {value} is not allowed.")

    old_value = describe_value(previous)
    new_value = describe_value(value)
    setattr(incident, field, value)
    incident.updated_at = now
    incident.save(update_fields=(field, "updated_at"))
    ActivityEvent.objects.create(
        incident=incident,
        actor=actor,
        action=action,
        old_value=old_value,
        new_value=new_value,
    )
    if field == "priority":
        revise_pending_targets(
            incident=incident,
            actor=actor,
            old_priority=previous,
            new_priority=value,
        )
        materialize_overdue(incident, now)
    elif field == "status":
        if previous == Incident.Status.NEW and value == Incident.Status.TRIAGED:
            complete_milestone(incident, "RESPONSE", now)
        if value == Incident.Status.RESOLVED:
            complete_milestone(incident, "RESOLUTION", now)
    return incident
