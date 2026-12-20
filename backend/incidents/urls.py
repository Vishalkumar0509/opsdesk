from django.urls import path

from .views import (
    IncidentActivityView,
    IncidentAssignmentView,
    IncidentCommentListCreateView,
    IncidentDetailView,
    IncidentListCreateView,
    IncidentPriorityView,
    IncidentSlaView,
    IncidentStatusView,
)

urlpatterns = [
    path("", IncidentListCreateView.as_view(), name="incident-list-create"),
    path("<int:pk>/status/", IncidentStatusView.as_view(), name="incident-status"),
    path("<int:pk>/priority/", IncidentPriorityView.as_view(), name="incident-priority"),
    path("<int:pk>/assignment/", IncidentAssignmentView.as_view(), name="incident-assignment"),
    path("<int:pk>/comments/", IncidentCommentListCreateView.as_view(), name="incident-comments"),
    path("<int:pk>/activity/", IncidentActivityView.as_view(), name="incident-activity"),
    path("<int:pk>/sla/", IncidentSlaView.as_view(), name="incident-sla"),
    path("<int:pk>/", IncidentDetailView.as_view(), name="incident-detail"),
]
