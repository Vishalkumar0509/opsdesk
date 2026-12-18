from rest_framework import serializers

from accounts.models import User

from .models import ActivityEvent, Incident


class StatusChangeSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Incident.Status.choices)


class PriorityChangeSerializer(serializers.Serializer):
    priority = serializers.ChoiceField(choices=Incident.Priority.choices)


class AssignmentChangeSerializer(serializers.Serializer):
    assigned_responder = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(role=User.Role.RESPONDER, is_active=True),
        allow_null=True,
    )


class ActivityEventSerializer(serializers.ModelSerializer):
    actor = serializers.CharField(source="actor.username", read_only=True)

    class Meta:
        model = ActivityEvent
        fields = ("id", "incident", "actor", "action", "old_value", "new_value", "created_at")
        read_only_fields = fields
