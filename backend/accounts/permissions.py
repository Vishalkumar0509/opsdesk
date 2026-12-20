from rest_framework.permissions import BasePermission

from .models import User


class IsAdministrator(BasePermission):
    """Allow user-management APIs only to authenticated OpsDesk admins."""

    message = "Only Administrators may manage users."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.role == User.Role.ADMINISTRATOR
        )
