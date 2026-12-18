from django.db import transaction
from django.utils import timezone

from .models import ActivityEvent, Incident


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
    previous = getattr(incident, field)
    if previous == value:
        return incident
    if field == "status" and (previous, value) not in ALLOWED_STATUS_TRANSITIONS:
        raise InvalidStatusTransition(f"Transition from {previous} to {value} is not allowed.")

    old_value = describe_value(previous)
    new_value = describe_value(value)
    setattr(incident, field, value)
    incident.updated_at = timezone.now()
    incident.save(update_fields=(field, "updated_at"))
    ActivityEvent.objects.create(
        incident=incident,
        actor=actor,
        action=action,
        old_value=old_value,
        new_value=new_value,
    )
    return incident
