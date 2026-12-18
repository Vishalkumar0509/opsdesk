from datetime import datetime, timedelta, timezone as datetime_timezone
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from accounts.models import User
from .models import ActivityEvent, Incident, SlaMilestone, SlaTargetRevision
from .services import change_incident_field
from .sla import configured_sla_targets, get_sla_representation, initialize_sla


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class SlaTrackingTests(TestCase):
    start = datetime(2026, 1, 15, 12, 0, tzinfo=datetime_timezone.utc)

    def setUp(self):
        self.employee = User.objects.create_user(
            username="mira.employee", password="fictional-test-1", role=User.Role.EMPLOYEE
        )
        self.other_employee = User.objects.create_user(
            username="noah.employee", password="fictional-test-2", role=User.Role.EMPLOYEE
        )
        self.responder = User.objects.create_user(
            username="ari.responder", password="fictional-test-3", role=User.Role.RESPONDER
        )
        with patch("django.utils.timezone.now", return_value=self.start):
            self.incident = Incident.objects.create(
                title="Fictional VPN access interruption",
                description="Test incident with no real user information.",
                category="Network",
                reporter=self.employee,
            )
            initialize_sla(self.incident, self.employee)

    def milestone(self, kind):
        return SlaMilestone.objects.get(incident=self.incident, kind=kind)

    def change(self, field, value, at):
        action = {
            "status": ActivityEvent.Action.STATUS_CHANGED,
            "priority": ActivityEvent.Action.PRIORITY_CHANGED,
        }[field]
        with patch("incidents.services.timezone.now", return_value=at):
            return change_incident_field(
                incident_id=self.incident.pk,
                actor=self.responder,
                field=field,
                value=value,
                action=action,
            )

    def test_configurable_defaults_cover_all_priorities(self):
        self.assertEqual(
            configured_sla_targets(),
            {
                "CRITICAL": {"response_seconds": 900, "resolution_seconds": 14400},
                "HIGH": {"response_seconds": 3600, "resolution_seconds": 28800},
                "MEDIUM": {"response_seconds": 14400, "resolution_seconds": 86400},
                "LOW": {"response_seconds": 28800, "resolution_seconds": 259200},
            },
        )
        custom = {
            "CRITICAL": {"response_seconds": 60, "resolution_seconds": 120},
            "HIGH": {"response_seconds": 180, "resolution_seconds": 240},
            "MEDIUM": {"response_seconds": 300, "resolution_seconds": 360},
            "LOW": {"response_seconds": 420, "resolution_seconds": 480},
        }
        with override_settings(OPSDESK_SLA_TARGETS=custom):
            self.assertEqual(configured_sla_targets(), custom)

        expected = {
            Incident.Priority.CRITICAL: (900, 14400),
            Incident.Priority.HIGH: (3600, 28800),
            Incident.Priority.MEDIUM: (14400, 86400),
            Incident.Priority.LOW: (28800, 259200),
        }
        for priority, (response_seconds, resolution_seconds) in expected.items():
            with self.subTest(priority=priority):
                incident = Incident.objects.create(
                    title=f"Fictional {priority} SLA configuration test",
                    description="Fictional data.", category="Network",
                    reporter=self.employee, priority=priority,
                )
                initialize_sla(incident, self.employee)
                self.assertEqual(
                    SlaMilestone.objects.get(incident=incident, kind=SlaMilestone.Kind.RESPONSE).target_seconds,
                    response_seconds,
                )
                self.assertEqual(
                    SlaMilestone.objects.get(incident=incident, kind=SlaMilestone.Kind.RESOLUTION).target_seconds,
                    resolution_seconds,
                )

    def test_initial_deadlines_are_utc_and_anchored_to_creation(self):
        response = self.milestone(SlaMilestone.Kind.RESPONSE)
        resolution = self.milestone(SlaMilestone.Kind.RESOLUTION)
        self.assertEqual(response.target_seconds, 14400)
        self.assertEqual(resolution.target_seconds, 86400)
        self.assertEqual(response.deadline, self.start + timedelta(hours=4))
        self.assertEqual(resolution.deadline, self.start + timedelta(hours=24))
        self.assertIsNotNone(response.deadline.tzinfo)
        self.assertEqual(SlaTargetRevision.objects.get(incident=self.incident).actor, self.employee)

    def test_pending_at_risk_boundary_and_deadline_boundary(self):
        deadline = self.milestone(SlaMilestone.Kind.RESPONSE).deadline
        threshold = timedelta(minutes=48)  # 20% of the four-hour Medium response target.
        before = get_sla_representation(self.incident.pk, deadline - threshold - timedelta(microseconds=1))
        at = get_sla_representation(self.incident.pk, deadline - threshold)
        at_deadline = get_sla_representation(self.incident.pk, deadline)
        after = get_sla_representation(self.incident.pk, deadline + timedelta(microseconds=1))
        self.assertEqual(before["response"]["state"], "PENDING")
        self.assertEqual(at["response"]["state"], "AT_RISK")
        self.assertEqual(at_deadline["response"]["state"], "AT_RISK")
        self.assertEqual(after["response"]["state"], "BREACHED")
        self.assertEqual(self.milestone(SlaMilestone.Kind.RESPONSE).breached_at, deadline)

    def test_at_risk_threshold_uses_fifteen_minute_floor(self):
        self.change("priority", Incident.Priority.HIGH, self.start)
        milestone = self.milestone(SlaMilestone.Kind.RESPONSE)
        self.assertEqual(milestone.deadline, self.start + timedelta(hours=1))
        result = get_sla_representation(self.incident.pk, milestone.deadline - timedelta(minutes=15))
        self.assertEqual(result["response"]["state"], "AT_RISK")
        earlier = get_sla_representation(
            self.incident.pk,
            milestone.deadline - timedelta(minutes=15, microseconds=1),
        )
        self.assertEqual(earlier["response"]["state"], "PENDING")

    def test_response_milestone_records_met_and_breached_completion(self):
        self.change("status", Incident.Status.TRIAGED, self.start + timedelta(minutes=10))
        response = self.milestone(SlaMilestone.Kind.RESPONSE)
        self.assertEqual(response.state, SlaMilestone.State.MET)
        self.assertEqual(response.completed_at, self.start + timedelta(minutes=10))
        self.assertIsNone(response.breached_at)

        with patch("django.utils.timezone.now", return_value=self.start):
            late_incident = Incident.objects.create(
                title="Fictional late response test",
                description="Fictional data.", category="Network", reporter=self.employee,
            )
            initialize_sla(late_incident, self.employee)
        with patch("incidents.services.timezone.now", return_value=self.start + timedelta(hours=5)):
            change_incident_field(
                incident_id=late_incident.pk,
                actor=self.responder,
                field="status",
                value=Incident.Status.TRIAGED,
                action=ActivityEvent.Action.STATUS_CHANGED,
            )
        late = SlaMilestone.objects.get(incident=late_incident, kind=SlaMilestone.Kind.RESPONSE)
        self.assertEqual(late.state, SlaMilestone.State.BREACHED)
        self.assertEqual(late.breached_at, self.start + timedelta(hours=4))
        self.assertEqual(late.completed_at, self.start + timedelta(hours=5))

    def test_resolution_met_and_breached_outcomes(self):
        for status in (Incident.Status.TRIAGED, Incident.Status.IN_PROGRESS):
            self.change("status", status, self.start + timedelta(minutes=2))
        self.change("status", Incident.Status.RESOLVED, self.start + timedelta(hours=20))
        resolution = self.milestone(SlaMilestone.Kind.RESOLUTION)
        self.assertEqual(resolution.state, SlaMilestone.State.MET)
        self.assertEqual(resolution.completed_at, self.start + timedelta(hours=20))

        late = Incident.objects.create(
            title="Fictional late resolution test", description="Fictional data.",
            category="Network", reporter=self.employee,
        )
        Incident.objects.filter(pk=late.pk).update(created_at=self.start)
        late.refresh_from_db()
        initialize_sla(late, self.employee)
        for status in (Incident.Status.TRIAGED, Incident.Status.IN_PROGRESS):
            with patch("incidents.services.timezone.now", return_value=self.start + timedelta(minutes=3)):
                change_incident_field(
                    incident_id=late.pk, actor=self.responder, field="status", value=status,
                    action=ActivityEvent.Action.STATUS_CHANGED,
                )
        with patch("incidents.services.timezone.now", return_value=self.start + timedelta(hours=25)):
            change_incident_field(
                incident_id=late.pk, actor=self.responder, field="status",
                value=Incident.Status.RESOLVED, action=ActivityEvent.Action.STATUS_CHANGED,
            )
        late_resolution = SlaMilestone.objects.get(incident=late, kind=SlaMilestone.Kind.RESOLUTION)
        self.assertEqual(late_resolution.state, SlaMilestone.State.BREACHED)
        self.assertEqual(late_resolution.breached_at, self.start + timedelta(hours=24))
        self.assertEqual(late_resolution.completed_at, self.start + timedelta(hours=25))

    def test_priority_change_snapshots_pending_deadlines_from_original_creation(self):
        self.change("priority", Incident.Priority.HIGH, self.start + timedelta(minutes=30))
        self.incident.refresh_from_db()
        response = self.milestone(SlaMilestone.Kind.RESPONSE)
        resolution = self.milestone(SlaMilestone.Kind.RESOLUTION)
        self.assertEqual(response.deadline, self.start + timedelta(hours=1))
        self.assertEqual(resolution.deadline, self.start + timedelta(hours=8))
        revision = SlaTargetRevision.objects.filter(
            incident=self.incident, kind=SlaTargetRevision.Kind.PRIORITY_CHANGE
        ).get()
        self.assertEqual(revision.actor, self.responder)
        self.assertEqual(revision.old_priority, Incident.Priority.MEDIUM)
        self.assertEqual(revision.new_priority, Incident.Priority.HIGH)
        self.assertEqual(
            revision.old_targets["response"]["deadline"],
            (self.start + timedelta(hours=4)).isoformat(),
        )
        self.assertEqual(revision.new_targets["response"]["deadline"], response.deadline.isoformat())
        self.assertTrue(
            ActivityEvent.objects.filter(
                incident=self.incident, action=ActivityEvent.Action.SLA_TARGET_REVISED
            ).exists()
        )

    def test_completed_outcome_and_target_snapshot_survive_priority_change_and_reopen(self):
        self.change("status", Incident.Status.TRIAGED, self.start + timedelta(minutes=10))
        response_before = self.milestone(SlaMilestone.Kind.RESPONSE)
        self.change("priority", Incident.Priority.HIGH, self.start + timedelta(minutes=20))
        response_after = self.milestone(SlaMilestone.Kind.RESPONSE)
        self.assertEqual(response_after.state, response_before.state)
        self.assertEqual(response_after.target_seconds, 14400)
        self.assertEqual(response_after.deadline, response_before.deadline)
        self.assertEqual(response_after.completed_at, response_before.completed_at)

        self.change("status", Incident.Status.IN_PROGRESS, self.start + timedelta(minutes=30))
        self.change("status", Incident.Status.RESOLVED, self.start + timedelta(hours=2))
        first_resolution = self.milestone(SlaMilestone.Kind.RESOLUTION)
        self.change("status", Incident.Status.IN_PROGRESS, self.start + timedelta(hours=3))
        self.change("status", Incident.Status.RESOLVED, self.start + timedelta(hours=4))
        reopened_resolution = self.milestone(SlaMilestone.Kind.RESOLUTION)
        self.assertEqual(reopened_resolution.state, first_resolution.state)
        self.assertEqual(reopened_resolution.completed_at, first_resolution.completed_at)
        self.assertEqual(reopened_resolution.deadline, first_resolution.deadline)

    def test_breached_outcome_and_target_snapshot_survive_priority_change(self):
        deadline = self.milestone(SlaMilestone.Kind.RESPONSE).deadline
        get_sla_representation(self.incident.pk, deadline + timedelta(seconds=1))
        before = self.milestone(SlaMilestone.Kind.RESPONSE)
        self.change("priority", Incident.Priority.HIGH, deadline + timedelta(minutes=1))
        after = self.milestone(SlaMilestone.Kind.RESPONSE)
        self.assertEqual(after.state, SlaMilestone.State.BREACHED)
        self.assertEqual(after.target_seconds, before.target_seconds)
        self.assertEqual(after.deadline, before.deadline)
        self.assertEqual(after.breached_at, before.breached_at)
        self.assertIsNone(after.completed_at)
        self.assertEqual(SlaTargetRevision.objects.filter(incident=self.incident).count(), 2)

    def test_recorded_sla_outcomes_reject_instance_mutation_and_deletion(self):
        self.change("status", Incident.Status.TRIAGED, self.start + timedelta(minutes=5))
        outcome = self.milestone(SlaMilestone.Kind.RESPONSE)
        outcome.target_seconds = 1
        with self.assertRaises(ValidationError):
            outcome.save()
        outcome.refresh_from_db()
        with self.assertRaises(ValidationError):
            outcome.delete()

    def test_priority_change_can_immediately_breach_a_new_pending_target(self):
        self.change("priority", Incident.Priority.CRITICAL, self.start + timedelta(hours=1))
        response = self.milestone(SlaMilestone.Kind.RESPONSE)
        self.assertEqual(response.state, SlaMilestone.State.BREACHED)
        self.assertEqual(response.deadline, self.start + timedelta(minutes=15))
        self.assertEqual(response.breached_at, response.deadline)

    def test_waiting_does_not_pause_or_shift_deadlines(self):
        original_deadline = self.milestone(SlaMilestone.Kind.RESOLUTION).deadline
        self.change("status", Incident.Status.TRIAGED, self.start + timedelta(minutes=1))
        self.change("status", Incident.Status.IN_PROGRESS, self.start + timedelta(minutes=2))
        self.change("status", Incident.Status.WAITING, self.start + timedelta(minutes=3))
        self.assertEqual(self.milestone(SlaMilestone.Kind.RESOLUTION).deadline, original_deadline)
        state = get_sla_representation(self.incident.pk, self.start + timedelta(hours=23))
        self.assertEqual(state["resolution"]["state"], "AT_RISK")

    def test_sla_get_is_read_only_and_obeys_employee_incident_visibility(self):
        other = Incident.objects.create(
            title="Another fictional issue", description="Fictional data.",
            category="Network", reporter=self.other_employee,
        )
        initialize_sla(other, self.other_employee)
        client = APIClient()
        client.force_authenticate(self.employee)
        own = client.get(f"/api/incidents/{self.incident.pk}/sla/")
        self.assertEqual(own.status_code, 200)
        self.assertEqual(own.json()["priority"], Incident.Priority.MEDIUM)
        self.assertEqual(own.json()["response"]["target_seconds"], 14400)
        self.assertEqual(len(own.json()["history"]), 1)
        self.assertEqual(client.get(f"/api/incidents/{other.pk}/sla/").status_code, 404)
        for method in ("post", "patch", "put", "delete"):
            with self.subTest(method=method):
                response = getattr(client, method)(f"/api/incidents/{self.incident.pk}/sla/")
                self.assertEqual(response.status_code, 405)
        client.force_authenticate(user=None)
        self.assertEqual(client.get(f"/api/incidents/{self.incident.pk}/sla/").status_code, 401)

    def test_sla_read_materializes_breach_once_without_duplicate_outcomes(self):
        deadline = self.milestone(SlaMilestone.Kind.RESPONSE).deadline
        first = get_sla_representation(self.incident.pk, deadline + timedelta(seconds=1))
        second = get_sla_representation(self.incident.pk, deadline + timedelta(hours=1))
        self.assertEqual(first["response"]["state"], "BREACHED")
        self.assertEqual(second["response"]["state"], "BREACHED")
        self.assertEqual(
            SlaMilestone.objects.filter(incident=self.incident, kind=SlaMilestone.Kind.RESPONSE).count(),
            1,
        )
        with self.assertRaises(IntegrityError), transaction.atomic():
            SlaMilestone.objects.create(
                incident=self.incident, kind=SlaMilestone.Kind.RESPONSE,
                target_seconds=1, deadline=self.start,
            )

    def test_sla_endpoint_persists_overdue_breach_idempotently(self):
        with patch("django.utils.timezone.now", return_value=self.start):
            incident = Incident.objects.create(
                title="Fictional overdue endpoint SLA test",
                description="Fictional data for endpoint regression coverage.",
                category="Network",
                reporter=self.employee,
                priority=Incident.Priority.CRITICAL,
            )
            initialize_sla(incident, self.employee)

        client = APIClient()
        client.force_authenticate(self.employee)
        url = f"/api/incidents/{incident.pk}/sla/"
        first_check_time = self.start + timedelta(minutes=30)
        second_check_time = self.start + timedelta(hours=1)
        initial_events = ActivityEvent.objects.filter(incident=incident).count()

        with patch("incidents.sla.timezone.now", return_value=first_check_time):
            first = client.get(url)
            self.assertEqual(first.status_code, 200)
            self.assertEqual(first.json()["response"]["state"], "BREACHED")
            self.assertEqual(first.json()["resolution"]["state"], "PENDING")
            first_breach_count = SlaMilestone.objects.filter(
                incident=incident, state=SlaMilestone.State.BREACHED
            ).count()
            self.assertEqual(first_breach_count, 1)
            persisted_response = SlaMilestone.objects.get(
                incident=incident, kind=SlaMilestone.Kind.RESPONSE
            )
            self.assertEqual(persisted_response.state, SlaMilestone.State.BREACHED)
            self.assertEqual(persisted_response.breached_at, self.start + timedelta(minutes=15))
            persisted_milestone_count = SlaMilestone.objects.filter(incident=incident).count()
            persisted_response_count = SlaMilestone.objects.filter(
                incident=incident, kind=SlaMilestone.Kind.RESPONSE
            ).count()
            persisted_breach_count = SlaMilestone.objects.filter(
                incident=incident, state=SlaMilestone.State.BREACHED
            ).count()
            persisted_breached_at = persisted_response.breached_at
            persisted_activity_count = ActivityEvent.objects.filter(incident=incident).count()

        with patch("incidents.sla.timezone.now", return_value=second_check_time):
            second = client.get(url)

        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.json()["response"]["state"], "BREACHED")
        self.assertEqual(second.json()["response"]["breached_at"], first.json()["response"]["breached_at"])
        self.assertEqual(second.json()["resolution"]["state"], "PENDING")
        response_milestones = SlaMilestone.objects.filter(
            incident=incident, kind=SlaMilestone.Kind.RESPONSE
        )
        self.assertEqual(response_milestones.count(), 1)
        self.assertEqual(response_milestones.get().state, SlaMilestone.State.BREACHED)
        self.assertEqual(response_milestones.get().breached_at, persisted_breached_at)
        self.assertEqual(SlaMilestone.objects.filter(incident=incident).count(), persisted_milestone_count)
        self.assertEqual(response_milestones.count(), persisted_response_count)
        self.assertEqual(
            SlaMilestone.objects.filter(incident=incident, state=SlaMilestone.State.BREACHED).count(),
            persisted_breach_count,
        )
        self.assertEqual(ActivityEvent.objects.filter(incident=incident).count(), persisted_activity_count)
        self.assertEqual(persisted_activity_count, initial_events)

    def test_sla_or_activity_persistence_failure_rolls_back_priority_change(self):
        response = self.milestone(SlaMilestone.Kind.RESPONSE)
        old_deadline = response.deadline
        with patch("incidents.sla.SlaTargetRevision.objects.create", side_effect=RuntimeError("audit failure")):
            with self.assertRaises(RuntimeError):
                self.change("priority", Incident.Priority.HIGH, self.start + timedelta(minutes=1))
        self.incident.refresh_from_db()
        response.refresh_from_db()
        self.assertEqual(self.incident.priority, Incident.Priority.MEDIUM)
        self.assertEqual(response.deadline, old_deadline)
        self.assertFalse(
            ActivityEvent.objects.filter(incident=self.incident, action=ActivityEvent.Action.SLA_TARGET_REVISED).exists()
        )

        with patch("incidents.services.ActivityEvent.objects.create", side_effect=RuntimeError("event failure")):
            with self.assertRaises(RuntimeError):
                self.change("priority", Incident.Priority.HIGH, self.start + timedelta(minutes=1))
        self.incident.refresh_from_db()
        response.refresh_from_db()
        self.assertEqual(self.incident.priority, Incident.Priority.MEDIUM)
        self.assertEqual(response.deadline, old_deadline)
