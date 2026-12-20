from django.db import IntegrityError, transaction
from rest_framework import serializers

from .models import Incident, IncidentComment, generate_incident_reference


class IncidentSerializer(serializers.ModelSerializer):
    reporter = serializers.CharField(source="reporter.username", read_only=True)
    assigned_responder = serializers.CharField(
        source="assigned_responder.username",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = Incident
        fields = (
            "id",
            "reference",
            "title",
            "description",
            "category",
            "affected_service",
            "priority",
            "status",
            "reporter",
            "assigned_responder",
            "created_at",
            "updated_at",
        )
        read_only_fields = (
            "id",
            "reference",
            "priority",
            "status",
            "reporter",
            "assigned_responder",
            "created_at",
            "updated_at",
        )

    def validate(self, attrs):
        protected_fields = {
            "reporter",
            "reporter_id",
            "priority",
            "status",
            "assigned_responder",
            "assigned_responder_id",
        }
        supplied = protected_fields.intersection(self.initial_data)
        if supplied:
            raise serializers.ValidationError(
                {field: "This field is assigned by the server." for field in sorted(supplied)}
            )
        return attrs

    def create(self, validated_data):
        reporter = validated_data.pop("reporter")
        for _ in range(5):
            reference = generate_incident_reference()
            try:
                with transaction.atomic():
                    return Incident.objects.create(
                        reference=reference,
                        reporter=reporter,
                        **validated_data,
                    )
            except IntegrityError:
                if not Incident.objects.filter(reference=reference).exists():
                    raise
        raise serializers.ValidationError(
            {"reference": "Could not allocate a unique incident reference. Please retry."}
        )


class IncidentCommentSerializer(serializers.ModelSerializer):
    author = serializers.CharField(source="author.username", read_only=True)

    class Meta:
        model = IncidentComment
        fields = ("id", "author", "body", "created_at")
        read_only_fields = ("id", "author", "created_at")

    def validate(self, attrs):
        protected_fields = {"author", "author_id", "incident", "incident_id", "created_at"}
        supplied = protected_fields.intersection(self.initial_data)
        if supplied:
            raise serializers.ValidationError(
                {field: "This field is assigned by the server." for field in sorted(supplied)}
            )
        return attrs

    def validate_body(self, value):
        body = value.strip()
        if not body:
            raise serializers.ValidationError("A comment cannot be blank.")
        return body
