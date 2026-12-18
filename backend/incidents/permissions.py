from rest_framework.permissions import BasePermission


class CanCreateAndReadIncidents(BasePermission):
    """All authenticated users can create; visibility is scoped by role."""

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        return request.user.role in {
            request.user.Role.EMPLOYEE,
            request.user.Role.RESPONDER,
            request.user.Role.TEAM_LEAD,
            request.user.Role.ADMINISTRATOR,
        }

    def has_object_permission(self, request, view, obj):
        role = request.user.role
        if role == request.user.Role.EMPLOYEE:
            return obj.reporter_id == request.user.pk
        return role in {
            request.user.Role.RESPONDER,
            request.user.Role.TEAM_LEAD,
            request.user.Role.ADMINISTRATOR,
        }
