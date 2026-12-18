from datetime import datetime, timedelta, timezone
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from accounts.models import User
from .models import ActivityEvent, Incident, SlaMilestone
from .sla import initialize_sla


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class DashboardTests(TestCase):
    now = datetime(2026, 2, 1, 12, 0, tzinfo=timezone.utc)
    def setUp(self):
        self.employee = User.objects.create_user(username="dash.employee", password="fake", role=User.Role.EMPLOYEE)
        self.other = User.objects.create_user(username="dash.other", password="fake", role=User.Role.EMPLOYEE)
        self.responder = User.objects.create_user(username="dash.responder", password="fake", role=User.Role.RESPONDER)
        self.zero_responder = User.objects.create_user(username="dash.zero", password="fake", role=User.Role.RESPONDER)
        self.client = APIClient()

    def create_incident(self, reporter, *, assigned=None, priority=Incident.Priority.MEDIUM, status=Incident.Status.NEW):
        incident = Incident.objects.create(
            title="Fictional dashboard issue", description="Fictional data.", category="Network",
            reporter=reporter, assigned_responder=assigned, priority=priority, status=status,
        )
        initialize_sla(incident, reporter)
        return incident

    def test_employee_dashboard_is_scoped_and_returns_zero_filled_metrics(self):
        own = self.create_incident(self.employee)
        other = self.create_incident(self.other, assigned=self.responder, priority=Incident.Priority.CRITICAL)
        ActivityEvent.objects.create(incident=own, actor=self.employee, action=ActivityEvent.Action.STATUS_CHANGED,
                                     old_value={"status": "NEW"}, new_value={"status": "TRIAGED"})
        ActivityEvent.objects.create(incident=other, actor=self.other, action=ActivityEvent.Action.STATUS_CHANGED,
                                     old_value={"status": "NEW"}, new_value={"status": "TRIAGED"})
        self.client.force_authenticate(self.employee)
        response = self.client.get("/api/dashboard/")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["incident_count"], 1)
        self.assertEqual(body["open_incidents"], 1)
        self.assertEqual(body["unassigned_incidents"], 1)
        self.assertEqual(body["priority_distribution"]["CRITICAL"], 0)
        self.assertEqual(len(body["recent_activity"]), 1)
        self.assertEqual(body["recent_activity"][0]["incident_id"], own.pk)

    def test_staff_dashboard_includes_zero_workload_active_responders(self):
        self.create_incident(self.employee, assigned=self.responder)
        self.client.force_authenticate(self.responder)
        body = self.client.get("/api/dashboard/").json()
        self.assertEqual(body["incident_count"], 1)
        self.assertEqual({item["id"] for item in body["responder_workload"]}, {self.responder.pk, self.zero_responder.pk})
        workloads = {item["id"]: item["open_incidents"] for item in body["responder_workload"]}
        self.assertEqual(workloads[self.responder.pk], 1)
        self.assertEqual(workloads[self.zero_responder.pk], 0)

    def test_unauthenticated_dashboard_is_denied(self):
        self.assertEqual(self.client.get("/api/dashboard/").status_code, 401)

    def test_all_approved_roles_can_read_dashboard(self):
        for role in (User.Role.EMPLOYEE, User.Role.RESPONDER, User.Role.TEAM_LEAD, User.Role.ADMINISTRATOR):
            user = User.objects.create_user(username=f"role.{role.lower()}", password="fake", role=role)
            self.client.force_authenticate(user)
            with self.subTest(role=role):
                self.assertEqual(self.client.get("/api/dashboard/").status_code, 200)

    def test_unsupported_role_fails_closed_in_api_and_service(self):
        from .dashboard import build_dashboard
        user = User.objects.create_user(username="invalid.role", password="fake", role="UNKNOWN")
        self.client.force_authenticate(user)
        self.assertEqual(self.client.get("/api/dashboard/").status_code, 403)
        with self.assertRaises(ValueError):
            build_dashboard(user, now=self.now)

    def test_empty_dashboard_has_zero_counts_and_empty_collections(self):
        self.client.force_authenticate(self.employee)
        response = self.client.get("/api/dashboard/")
        body = response.json()
        self.assertEqual(body["incident_count"], 0)
        self.assertEqual(body["open_incidents"], 0)
        self.assertTrue(all(value == 0 for value in body["status_distribution"].values()))
        self.assertTrue(all(value == 0 for value in body["priority_distribution"].values()))
        self.assertEqual(body["sla"], {"at_risk_milestones": 0, "breached_milestones": 0})
        self.assertEqual(body["recent_activity"], [])
        self.assertEqual(body["responder_workload"], [])

    def test_staff_workload_lists_active_responders_for_all_management_roles(self):
        self.zero_responder.is_active = False
        self.zero_responder.save(update_fields=("is_active",))
        active_zero = User.objects.create_user(username="dash.zero.active", password="fake", role=User.Role.RESPONDER)
        for role, user in (
            (User.Role.RESPONDER, self.responder),
            (User.Role.TEAM_LEAD, User.objects.create_user(username="dash.lead", password="fake", role=User.Role.TEAM_LEAD)),
            (User.Role.ADMINISTRATOR, User.objects.create_user(username="dash.admin", password="fake", role=User.Role.ADMINISTRATOR)),
        ):
            self.client.force_authenticate(user)
            with self.subTest(role=role):
                workload = self.client.get("/api/dashboard/").json()["responder_workload"]
                self.assertIn(active_zero.pk, {row["id"] for row in workload})
                self.assertNotIn(self.zero_responder.pk, {row["id"] for row in workload})

    def test_dashboard_metrics_sla_boundaries_and_terminal_outcomes(self):
        from unittest.mock import patch
        with patch("django.utils.timezone.now", return_value=self.now - timedelta(hours=4)):
            own = self.create_incident(self.employee, priority=Incident.Priority.MEDIUM)
            resolved = self.create_incident(self.employee, status=Incident.Status.RESOLVED)
            closed = self.create_incident(self.employee, status=Incident.Status.CLOSED)
        # Response deadline is exactly at now: not breached; with 4h target it is at-risk at boundary.
        response = SlaMilestone.objects.get(incident=own, kind=SlaMilestone.Kind.RESPONSE)
        response.deadline = self.now
        response.target_seconds = 14400
        response.save(update_fields=("deadline", "target_seconds"))
        resolution = SlaMilestone.objects.get(incident=own, kind=SlaMilestone.Kind.RESOLUTION)
        resolution.deadline = self.now + timedelta(minutes=48)
        resolution.target_seconds = 86400
        resolution.save(update_fields=("deadline", "target_seconds"))
        # Equality at deadline remains pending; overdue strictly-before-now becomes breached.
        closed_response = SlaMilestone.objects.get(incident=closed, kind=SlaMilestone.Kind.RESPONSE)
        closed_response.state = SlaMilestone.State.MET
        closed_response.completed_at = self.now - timedelta(minutes=1)
        closed_response.save(update_fields=("state", "completed_at"))
        closed_resolution = SlaMilestone.objects.get(incident=closed, kind=SlaMilestone.Kind.RESOLUTION)
        closed_resolution.state = SlaMilestone.State.BREACHED
        closed_resolution.breached_at = closed_resolution.deadline
        closed_resolution.save(update_fields=("state", "breached_at"))
        overdue = SlaMilestone.objects.get(incident=resolved, kind=SlaMilestone.Kind.RESPONSE)
        overdue.deadline = self.now - timedelta(microseconds=1)
        overdue.save(update_fields=("deadline",))

        self.client.force_authenticate(self.employee)
        with patch("incidents.dashboard.timezone.now", return_value=self.now):
            first = self.client.get("/api/dashboard/").json()
            snapshot = list(SlaMilestone.objects.filter(incident__reporter=self.employee).values_list("id", "state", "breached_at"))
            second = self.client.get("/api/dashboard/").json()
        self.assertEqual(first["incident_count"], 3)
        self.assertEqual(first["open_incidents"], 1)
        self.assertEqual(first["unassigned_incidents"], 1)
        self.assertEqual(first["status_distribution"]["RESOLVED"], 1)
        self.assertEqual(first["status_distribution"]["CLOSED"], 1)
        self.assertEqual(first["priority_distribution"]["MEDIUM"], 3)
        self.assertEqual(first["sla"]["at_risk_milestones"], 2)
        self.assertEqual(first["sla"]["breached_milestones"], 2)
        self.assertEqual(snapshot, list(SlaMilestone.objects.filter(incident__reporter=self.employee).values_list("id", "state", "breached_at")))
        self.assertEqual(first["sla"], second["sla"])
        self.assertEqual(SlaMilestone.objects.filter(incident=own).count(), 2)
        self.assertEqual(SlaMilestone.objects.filter(incident=resolved).count(), 2)
        self.assertEqual(SlaMilestone.objects.filter(incident=closed).count(), 2)
        met_after = SlaMilestone.objects.get(incident=closed, kind=SlaMilestone.Kind.RESPONSE)
        breached_after = SlaMilestone.objects.get(incident=closed, kind=SlaMilestone.Kind.RESOLUTION)
        self.assertEqual(met_after.state, SlaMilestone.State.MET)
        self.assertEqual(met_after.completed_at, self.now - timedelta(minutes=1))
        self.assertEqual(breached_after.state, SlaMilestone.State.BREACHED)
        original_breached_at = closed_resolution.deadline
        self.assertEqual(breached_after.breached_at, original_breached_at)
        self.assertEqual(SlaMilestone.objects.filter(incident__reporter=self.employee, state=SlaMilestone.State.BREACHED).count(), 2)

    def test_activity_is_newest_first_limited_and_scoped(self):
        own = self.create_incident(self.employee)
        other_incident = self.create_incident(self.other)
        for index in range(12):
            ActivityEvent.objects.create(
                incident=own, actor=self.employee, action=ActivityEvent.Action.STATUS_CHANGED,
                old_value={"sequence": index}, new_value={"sequence": index},
            )
        secret_event = ActivityEvent.objects.create(
            incident=other_incident, actor=self.other, action=ActivityEvent.Action.STATUS_CHANGED,
            old_value={"private_fixture": "must-not-leak"}, new_value={"private_fixture": "must-not-leak"},
        )
        ActivityEvent.objects.filter(incident=own).update(created_at=self.now)
        ActivityEvent.objects.filter(pk__lt=secret_event.pk, incident=own).update(created_at=self.now - timedelta(minutes=1))
        self.client.force_authenticate(self.employee)
        events = self.client.get("/api/dashboard/").json()["recent_activity"]
        self.assertEqual(len(events), 10)
        self.assertEqual(events, sorted(events, key=lambda event: event["id"], reverse=True))
        self.assertNotIn(other_incident.pk, {event["incident_id"] for event in events})
        self.assertNotIn(other_incident.reference, {event["incident_reference"] for event in events})
        self.assertNotIn(self.other.username, {event["actor"] for event in events})
        self.assertNotIn("must-not-leak", str(events))

    def test_dashboard_query_count_does_not_grow_per_incident(self):
        for index in range(6):
            self.create_incident(self.employee, status=Incident.Status.NEW if index % 2 else Incident.Status.TRIAGED)
        self.client.force_authenticate(self.responder)
        with CaptureQueriesContext(connection) as small:
            self.client.get("/api/dashboard/")
        for index in range(12):
            self.create_incident(self.employee)
        with CaptureQueriesContext(connection) as larger:
            self.client.get("/api/dashboard/")
        self.assertEqual(len(small), len(larger))
