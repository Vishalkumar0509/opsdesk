from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import User
from .permissions import IsAdministrator
from .user_management_serializers import (
    CreateManagedUserSerializer,
    ManagedUserSerializer,
    ResetManagedUserPasswordSerializer,
    UpdateManagedUserSerializer,
)


class UserListCreateView(APIView):
    permission_classes = (IsAdministrator,)

    def get(self, request):
        users = User.objects.order_by("username")
        return Response(ManagedUserSerializer(users, many=True).data)

    def post(self, request):
        serializer = CreateManagedUserSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                user = serializer.save()
        except IntegrityError as error:
            # Covers concurrent attempts that pass serializer uniqueness checks.
            raise ValidationError({"username": "A user with that username already exists."}) from error
        return Response(ManagedUserSerializer(user).data, status=status.HTTP_201_CREATED)


class UserDetailView(APIView):
    permission_classes = (IsAdministrator,)

    def patch(self, request, pk):
        serializer = UpdateManagedUserSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        changes = serializer.validated_data

        with transaction.atomic():
            # Lock the active-admin set before evaluating the invariant so two
            # concurrent demotions cannot both remove the final administrator.
            active_admins = list(
                User.objects.select_for_update()
                .filter(role=User.Role.ADMINISTRATOR, is_active=True)
                .order_by("pk")
            )
            target = get_object_or_404(User.objects.select_for_update(), pk=pk)
            new_role = changes.get("role", target.role)
            new_is_active = changes.get("is_active", target.is_active)

            if target.pk == request.user.pk and target.is_active and not new_is_active:
                raise ValidationError({"is_active": "You cannot deactivate your own account."})

            was_active_admin = target.is_active and target.role == User.Role.ADMINISTRATOR
            remains_active_admin = new_is_active and new_role == User.Role.ADMINISTRATOR
            if was_active_admin and not remains_active_admin and len(active_admins) <= 1:
                error_field = "is_active" if not new_is_active else "role"
                raise ValidationError(
                    {error_field: "The last active Administrator cannot be deactivated or demoted."}
                )

            for field, value in changes.items():
                setattr(target, field, value)
            target.save(update_fields=tuple(changes))

        return Response(ManagedUserSerializer(target).data)


class UserPasswordResetView(APIView):
    permission_classes = (IsAdministrator,)

    def post(self, request, pk):
        target = get_object_or_404(User, pk=pk)
        serializer = ResetManagedUserPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        target.set_password(serializer.validated_data["password"])
        target.save(update_fields=("password",))
        return Response({"detail": "Password reset successfully."}, status=status.HTTP_200_OK)
