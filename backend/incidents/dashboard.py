from datetime import timedelta

from django.db.models import Count, Q
from django.utils import timezone

from accounts.models import User
from .models import ActivityEvent, Incident, SlaMilestone
from .sla import AT_RISK_FRACTION, AT_RISK_MINIMUM, materialize_overdue_for_incidents


OPEN_STATUSES = (Incident.Status.NEW, Incident.Status.TRIAGED, Incident.Status.IN_PROGRESS, Incident.Status.WAITING)
RECENT_ACTIVITY_LIMIT = 10


def build_dashboard(user, *, now=None):
    """Aggregate dashboard data only from incidents visible to this authenticated user."""
    now = now or timezone.now()
    allowed_roles = {User.Role.EMPLOYEE, User.Role.RESPONDER, User.Role.TEAM_LEAD, User.Role.ADMINISTRATOR}
    if not user.is_authenticated or user.role not in allowed_roles:
        raise ValueError("Dashboard access requires an authenticated user with an approved role.")
    incidents = Incident.objects.all()
    if user.role == User.Role.EMPLOYEE:
        incidents = incidents.filter(reporter_id=user.pk)
    incident_ids = incidents.order_by().values("pk")

    status_counts = {key: 0 for key, _ in Incident.Status.choices}
    status_counts.update(dict(incidents.values_list("status").annotate(total=Count("pk"))))
    priority_counts = {key: 0 for key, _ in Incident.Priority.choices}
    priority_counts.update(dict(incidents.values_list("priority").annotate(total=Count("pk"))))

    materialize_overdue_for_incidents(incidents, now=now)
    sla_queryset = SlaMilestone.objects.filter(incident_id__in=incident_ids)
    breached_count = sla_queryset.filter(state=SlaMilestone.State.BREACHED).count()
    pending = sla_queryset.filter(state=SlaMilestone.State.PENDING).values_list("deadline", "target_seconds")
    at_risk_count = sum(
        milestone_deadline - now <= max(timedelta(seconds=target_seconds * AT_RISK_FRACTION), AT_RISK_MINIMUM)
        for milestone_deadline, target_seconds in pending
    )

    workload = []
    if user.role != User.Role.EMPLOYEE:
        workload = list(
            User.objects.filter(role=User.Role.RESPONDER, is_active=True)
            .annotate(open_incidents=Count(
                "assigned_incidents",
                filter=Q(assigned_incidents__status__in=OPEN_STATUSES, assigned_incidents__pk__in=incident_ids),
            ))
            .order_by("username")
            .values("id", "username", "open_incidents")
        )
    activity = list(
        ActivityEvent.objects.filter(incident_id__in=incident_ids)
        .select_related("actor", "incident")
        .order_by("-created_at", "-id")[:RECENT_ACTIVITY_LIMIT]
    )
    return {
        "role": user.role,
        "incident_count": sum(status_counts.values()),
        "open_incidents": sum(status_counts[status] for status in OPEN_STATUSES),
        "status_distribution": status_counts,
        "priority_distribution": priority_counts,
        "unassigned_incidents": incidents.filter(status__in=OPEN_STATUSES, assigned_responder__isnull=True).count(),
        "sla": {"at_risk_milestones": at_risk_count, "breached_milestones": breached_count},
        "responder_workload": workload,
        "recent_activity": [{
            "id": event.pk,
            "incident_id": event.incident_id,
            "incident_reference": event.incident.reference,
            "actor": event.actor.username,
            "action": event.action,
            "created_at": event.created_at,
            "old_value": event.old_value,
            "new_value": event.new_value,
        } for event in activity],
    }
