from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from .models import ActivityEvent, Incident, IncidentComment
from .dashboard import build_dashboard
from .permissions import CanCreateAndReadIncidents, CanManageIncidents
from .serializers import IncidentCommentSerializer, IncidentSerializer
from .services import InvalidStatusTransition, change_incident_field
from .sla import get_sla_representation, initialize_sla
from .workflow_serializers import (
    ActivityEventSerializer,
    AssignmentChangeSerializer,
    PriorityChangeSerializer,
    StatusChangeSerializer,
)


def visible_incidents_for(user):
    queryset = Incident.objects.select_related("reporter", "assigned_responder")
    if user.role == user.Role.EMPLOYEE:
        return queryset.filter(reporter=user)
    return queryset


class IncidentListCreateView(generics.ListCreateAPIView):
    serializer_class = IncidentSerializer
    permission_classes = (IsAuthenticated, CanCreateAndReadIncidents)

    def get_queryset(self):
        return visible_incidents_for(self.request.user)

    def perform_create(self, serializer):
        with transaction.atomic():
            incident = serializer.save(reporter=self.request.user)
            initialize_sla(incident, self.request.user)


class IncidentDetailView(generics.RetrieveAPIView):
    serializer_class = IncidentSerializer
    permission_classes = (IsAuthenticated, CanCreateAndReadIncidents)

    def get_queryset(self):
        return visible_incidents_for(self.request.user)


class IncidentManagementView(APIView):
    permission_classes = (IsAuthenticated, CanCreateAndReadIncidents, CanManageIncidents)

    def get_incident(self, request, pk):
        return get_object_or_404(visible_incidents_for(request.user), pk=pk)


class IncidentStatusView(IncidentManagementView):
    def patch(self, request, pk):
        incident = self.get_incident(request, pk)
        serializer = StatusChangeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        new_status = serializer.validated_data["status"]
        try:
            incident = change_incident_field(
                incident_id=incident.pk,
                actor=request.user,
                field="status",
                value=new_status,
                action=ActivityEvent.Action.STATUS_CHANGED,
            )
        except InvalidStatusTransition as error:
            return Response({"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(IncidentSerializer(incident).data)


class IncidentPriorityView(IncidentManagementView):
    def patch(self, request, pk):
        incident = self.get_incident(request, pk)
        serializer = PriorityChangeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        incident = change_incident_field(
            incident_id=incident.pk,
            actor=request.user,
            field="priority",
            value=serializer.validated_data["priority"],
            action=ActivityEvent.Action.PRIORITY_CHANGED,
        )
        return Response(IncidentSerializer(incident).data)


def assignment_snapshot(user):
    if user is None:
        return None
    return {"id": user.pk, "username": user.username}


class IncidentAssignmentView(IncidentManagementView):
    def patch(self, request, pk):
        incident = self.get_incident(request, pk)
        serializer = AssignmentChangeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        incident = change_incident_field(
            incident_id=incident.pk,
            actor=request.user,
            field="assigned_responder",
            value=serializer.validated_data["assigned_responder"],
            action=ActivityEvent.Action.ASSIGNMENT_CHANGED,
            describe_value=assignment_snapshot,
        )
        return Response(IncidentSerializer(incident).data)


class IncidentActivityView(generics.ListAPIView):
    serializer_class = ActivityEventSerializer
    permission_classes = (IsAuthenticated, CanCreateAndReadIncidents)

    def get_queryset(self):
        return ActivityEvent.objects.filter(
            incident_id=self.kwargs["pk"],
            incident__in=visible_incidents_for(self.request.user).values("pk"),
        ).select_related("actor", "incident")

    def list(self, request, *args, **kwargs):
        if not visible_incidents_for(request.user).filter(pk=kwargs["pk"]).exists():
            return Response(status=status.HTTP_404_NOT_FOUND)
        return super().list(request, *args, **kwargs)


class IncidentCommentListCreateView(APIView):
    permission_classes = (IsAuthenticated, CanCreateAndReadIncidents)

    def get_incident(self, request, pk):
        return get_object_or_404(visible_incidents_for(request.user), pk=pk)

    def get(self, request, pk):
        incident = self.get_incident(request, pk)
        comments = IncidentComment.objects.filter(incident=incident).select_related("author")
        return Response(IncidentCommentSerializer(comments, many=True).data)

    def post(self, request, pk):
        incident = self.get_incident(request, pk)
        serializer = IncidentCommentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            comment = serializer.save(incident=incident, author=request.user)
            ActivityEvent.objects.create(
                incident=incident,
                actor=request.user,
                action=ActivityEvent.Action.COMMENT_ADDED,
                old_value=None,
                new_value={"comment_id": comment.pk, "body": comment.body},
            )
        return Response(IncidentCommentSerializer(comment).data, status=status.HTTP_201_CREATED)


class IncidentSlaView(APIView):
    permission_classes = (IsAuthenticated, CanCreateAndReadIncidents)

    def get(self, request, pk):
        incident = get_object_or_404(visible_incidents_for(request.user), pk=pk)
        return Response(get_sla_representation(incident.pk))


class DashboardView(APIView):
    permission_classes = (IsAuthenticated, CanCreateAndReadIncidents)

    def get(self, request):
        return Response(build_dashboard(request.user))
