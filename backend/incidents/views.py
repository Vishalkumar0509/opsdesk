from rest_framework import generics
from rest_framework.permissions import IsAuthenticated

from .models import Incident
from .permissions import CanCreateAndReadIncidents
from .serializers import IncidentSerializer


class IncidentListCreateView(generics.ListCreateAPIView):
    serializer_class = IncidentSerializer
    permission_classes = (IsAuthenticated, CanCreateAndReadIncidents)

    def get_queryset(self):
        queryset = Incident.objects.select_related("reporter", "assigned_responder")
        if self.request.user.role == self.request.user.Role.EMPLOYEE:
            return queryset.filter(reporter=self.request.user)
        return queryset

    def perform_create(self, serializer):
        serializer.save(reporter=self.request.user)


class IncidentDetailView(generics.RetrieveAPIView):
    serializer_class = IncidentSerializer
    permission_classes = (IsAuthenticated, CanCreateAndReadIncidents)

    def get_queryset(self):
        queryset = Incident.objects.select_related("reporter", "assigned_responder")
        if self.request.user.role == self.request.user.Role.EMPLOYEE:
            return queryset.filter(reporter=self.request.user)
        return queryset
