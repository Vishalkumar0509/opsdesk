import json
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.db.models.deletion import ProtectedError
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from accounts.models import User
from .models import ActivityEvent, Incident


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class IdentityAndIncidentAPITests(TestCase):
    def setUp(self):
        self.reporter = User.objects.create_user(
            username="sam.employee",
            password="test-password-1",
            role=User.Role.EMPLOYEE,
        )
        self.other_reporter = User.objects.create_user(
            username="lee.employee",
            password="test-password-2",
            role=User.Role.EMPLOYEE,
        )
        self.responder = User.objects.create_user(
            username="alex.responder",
            password="test-password-3",
            role=User.Role.RESPONDER,
        )
        self.team_lead = User.objects.create_user(
            username="morgan.lead",
            password="test-password-4",
            role=User.Role.TEAM_LEAD,
        )
        self.administrator = User.objects.create_user(
            username="casey.admin",
            password="test-password-5",
            role=User.Role.ADMINISTRATOR,
        )
        self.client = APIClient()

    @staticmethod
    def incident_payload(**overrides):
        payload = {
            "title": "Laptop cannot join office Wi-Fi",
            "description": "The laptop reports that the saved network is unavailable.",
            "category": "Network",
            "affected_service": "Office Wi-Fi",
        }
        payload.update(overrides)
        return payload

    def create_incident(self, reporter, **overrides):
        return Incident.objects.create(
            title=overrides.get("title", "VPN connection fails"),
            description="The employee receives a connection timeout.",
            category="Network",
            reporter=reporter,
        )

    def test_user_roles_default_and_authentication_fields(self):
        self.assertEqual(self.reporter.role, User.Role.EMPLOYEE)
        self.assertEqual(self.responder.role, User.Role.RESPONDER)
        self.assertEqual(self.team_lead.role, User.Role.TEAM_LEAD)
        self.assertEqual(self.administrator.role, User.Role.ADMINISTRATOR)
        self.assertTrue(self.reporter.check_password("test-password-1"))
        self.assertFalse(hasattr(self.reporter, "password_hash"))

    def test_csrf_endpoint_sets_token_and_cookie(self):
        client = APIClient(enforce_csrf_checks=True)
        response = client.get("/api/auth/csrf/")

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["csrfToken"])
        self.assertIn("csrftoken", response.cookies)

    def test_login_requires_csrf_and_returns_safe_user_data(self):
        client = APIClient(enforce_csrf_checks=True)
        payload = {"username": "sam.employee", "password": "test-password-1"}

        rejected = client.post("/api/auth/login/", payload, format="json")
        self.assertEqual(rejected.status_code, 403)

        token = client.get("/api/auth/csrf/").json()["csrfToken"]
        response = client.post(
            "/api/auth/login/",
            payload,
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["user"]["role"], User.Role.EMPLOYEE)
        self.assertNotIn("password", json.dumps(response.json()).lower())
        self.assertIn("sessionid", response.cookies)

    def test_invalid_credentials_return_401(self):
        client = APIClient(enforce_csrf_checks=True)
        token = client.get("/api/auth/csrf/").json()["csrfToken"]
        response = client.post(
            "/api/auth/login/",
            {"username": "sam.employee", "password": "wrong-password"},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )

        self.assertEqual(response.status_code, 401)

    def test_me_and_incidents_require_authentication_with_401(self):
        for path in ("/api/auth/me/", "/api/incidents/", "/api/incidents/999/"):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 401)

    def test_logout_requires_csrf_and_invalidates_session(self):
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(self.reporter)
        token = client.get("/api/auth/csrf/").json()["csrfToken"]

        rejected = client.post("/api/auth/logout/")
        self.assertEqual(rejected.status_code, 403)

        response = client.post("/api/auth/logout/", HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(client.get("/api/auth/me/").status_code, 401)

    def test_authenticated_user_can_get_me_without_sensitive_fields(self):
        self.client.force_authenticate(user=self.reporter)
        response = self.client.get("/api/auth/me/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["username"], "sam.employee")
        self.assertNotIn("password", response.json())

    def test_create_derives_reporter_and_uses_default_priority_and_status(self):
        self.client.force_authenticate(user=self.reporter)
        response = self.client.post("/api/incidents/", self.incident_payload(), format="json")

        self.assertEqual(response.status_code, 201)
        incident = Incident.objects.get(pk=response.json()["id"])
        self.assertEqual(incident.reporter, self.reporter)
        self.assertEqual(incident.priority, Incident.Priority.MEDIUM)
        self.assertEqual(incident.status, Incident.Status.NEW)
        self.assertIsNotNone(incident.created_at.tzinfo)
        self.assertRegex(incident.reference, r"^OPS-[A-F0-9]{12}$")

    def test_authenticated_incident_post_requires_csrf(self):
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(self.reporter)

        rejected = client.post("/api/incidents/", self.incident_payload(), format="json")
        self.assertEqual(rejected.status_code, 403)

        token = client.get("/api/auth/csrf/").json()["csrfToken"]
        accepted = client.post(
            "/api/incidents/",
            self.incident_payload(),
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(accepted.status_code, 201)

    def test_reference_is_unique_in_database(self):
        self.client.force_authenticate(user=self.reporter)
        first = self.client.post("/api/incidents/", self.incident_payload(), format="json")
        second = self.client.post(
            "/api/incidents/",
            self.incident_payload(title="Printer queue is stalled"),
            format="json",
        )

        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 201)
        self.assertNotEqual(first.json()["reference"], second.json()["reference"])
        self.assertEqual(Incident.objects.count(), 2)

    def test_reference_collision_retries_with_database_uniqueness_enforced(self):
        Incident.objects.create(
            reference="OPS-AAAAAAAAAAAA",
            title="Existing record",
            description="A fictional existing issue.",
            category="Network",
            reporter=self.reporter,
        )
        self.client.force_authenticate(user=self.other_reporter)
        with patch(
            "incidents.serializers.generate_incident_reference",
            side_effect=("OPS-AAAAAAAAAAAA", "OPS-BBBBBBBBBBBB"),
        ):
            response = self.client.post(
                "/api/incidents/",
                self.incident_payload(),
                format="json",
            )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["reference"], "OPS-BBBBBBBBBBBB")
        self.assertEqual(Incident.objects.count(), 2)

    def test_reporter_cannot_spoof_reporter_or_server_owned_fields(self):
        self.client.force_authenticate(user=self.reporter)
        response = self.client.post(
            "/api/incidents/",
            self.incident_payload(
                reporter=self.other_reporter.pk,
                priority=Incident.Priority.CRITICAL,
                status=Incident.Status.CLOSED,
            ),
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(Incident.objects.count(), 0)

    def test_invalid_and_missing_incident_fields_are_rejected(self):
        self.client.force_authenticate(user=self.reporter)
        missing = self.client.post(
            "/api/incidents/",
            {"title": "Missing details"},
            format="json",
        )
        invalid = self.client.post(
            "/api/incidents/",
            self.incident_payload(title="", category=""),
            format="json",
        )

        self.assertEqual(missing.status_code, 400)
        self.assertIn("description", missing.json())
        self.assertIn("category", missing.json())
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(Incident.objects.count(), 0)

    def test_employee_sees_only_own_incidents_in_list_and_detail(self):
        own = self.create_incident(self.reporter)
        other = self.create_incident(self.other_reporter)
        self.client.force_authenticate(user=self.reporter)

        listed = self.client.get("/api/incidents/")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual([item["id"] for item in listed.json()], [own.pk])
        self.assertEqual(self.client.get(f"/api/incidents/{own.pk}/").status_code, 200)
        self.assertEqual(self.client.get(f"/api/incidents/{other.pk}/").status_code, 404)

    def test_responder_and_team_lead_see_all_organisation_incidents(self):
        first = self.create_incident(self.reporter)
        second = self.create_incident(self.other_reporter)
        for user in (self.responder, self.team_lead, self.administrator):
            with self.subTest(role=user.role):
                self.client.force_authenticate(user=user)
                listed = self.client.get("/api/incidents/")
                self.assertEqual(listed.status_code, 200)
                self.assertEqual({item["id"] for item in listed.json()}, {first.pk, second.pk})
                self.assertEqual(self.client.get(f"/api/incidents/{second.pk}/").status_code, 200)

    def test_unrecognised_role_cannot_list_create_or_retrieve_incidents(self):
        invalid_user = User.objects.create_user(
            username="taylor.unknown",
            password="test-password-6",
            role="UNRECOGNISED",
        )
        incident = self.create_incident(self.reporter)
        self.client.force_authenticate(user=invalid_user)

        listed = self.client.get("/api/incidents/")
        created = self.client.post(
            "/api/incidents/",
            self.incident_payload(title="Should not be created"),
            format="json",
        )
        retrieved = self.client.get(f"/api/incidents/{incident.pk}/")

        self.assertEqual(listed.status_code, 403)
        self.assertEqual(created.status_code, 403)
        self.assertEqual(retrieved.status_code, 403)
        self.assertEqual(Incident.objects.count(), 1)


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class IncidentWorkflowAPITests(TestCase):
    allowed_transitions = {
        (Incident.Status.NEW, Incident.Status.TRIAGED),
        (Incident.Status.TRIAGED, Incident.Status.IN_PROGRESS),
        (Incident.Status.IN_PROGRESS, Incident.Status.WAITING),
        (Incident.Status.WAITING, Incident.Status.IN_PROGRESS),
        (Incident.Status.IN_PROGRESS, Incident.Status.RESOLVED),
        (Incident.Status.WAITING, Incident.Status.RESOLVED),
        (Incident.Status.RESOLVED, Incident.Status.CLOSED),
        (Incident.Status.RESOLVED, Incident.Status.IN_PROGRESS),
        (Incident.Status.CLOSED, Incident.Status.IN_PROGRESS),
    }

    def setUp(self):
        self.employee = User.objects.create_user(
            username="jamie.reporter",
            password="test-password-1",
            role=User.Role.EMPLOYEE,
        )
        self.other_employee = User.objects.create_user(
            username="pat.reporter",
            password="test-password-2",
            role=User.Role.EMPLOYEE,
        )
        self.responder = User.objects.create_user(
            username="riley.responder",
            password="test-password-3",
            role=User.Role.RESPONDER,
        )
        self.other_responder = User.objects.create_user(
            username="sky.responder",
            password="test-password-4",
            role=User.Role.RESPONDER,
        )
        self.inactive_responder = User.objects.create_user(
            username="inactive.responder",
            password="test-password-5",
            role=User.Role.RESPONDER,
            is_active=False,
        )
        self.team_lead = User.objects.create_user(
            username="alex.teamlead",
            password="test-password-6",
            role=User.Role.TEAM_LEAD,
        )
        self.administrator = User.objects.create_user(
            username="drew.admin",
            password="test-password-7",
            role=User.Role.ADMINISTRATOR,
        )
        self.client = APIClient()
        self.incident = self.make_incident(self.employee)

    @staticmethod
    def make_incident(reporter, **overrides):
        return Incident.objects.create(
            title=overrides.get("title", "Email client repeatedly disconnects"),
            description="A fictional employee reports repeated connection loss.",
            category="Workstation software",
            reporter=reporter,
            **{key: value for key, value in overrides.items() if key != "title"},
        )

    @staticmethod
    def payload(**overrides):
        data = {
            "title": "Email client repeatedly disconnects",
            "description": "A fictional employee reports repeated connection loss.",
            "category": "Workstation software",
        }
        data.update(overrides)
        return data

    def authenticate(self, user=None):
        self.client.force_authenticate(user=user or self.responder)

    def status_patch(self, incident, value, client=None):
        return (client or self.client).patch(
            f"/api/incidents/{incident.pk}/status/",
            {"status": value},
            format="json",
        )

    def test_complete_status_graph_and_rejects_every_other_transition(self):
        self.authenticate()
        states = [value for value, _label in Incident.Status.choices]

        for old_status in states:
            for new_status in states:
                with self.subTest(old=old_status, new=new_status):
                    Incident.objects.filter(pk=self.incident.pk).update(status=old_status)
                    ActivityEvent.objects.filter(incident=self.incident).delete()
                    response = self.status_patch(self.incident, new_status)
                    self.incident.refresh_from_db()

                    if old_status == new_status:
                        self.assertEqual(response.status_code, 200)
                        self.assertEqual(self.incident.status, old_status)
                        self.assertFalse(ActivityEvent.objects.filter(incident=self.incident).exists())
                    elif (old_status, new_status) in self.allowed_transitions:
                        self.assertEqual(response.status_code, 200)
                        self.assertEqual(self.incident.status, new_status)
                        event = ActivityEvent.objects.get(incident=self.incident)
                        self.assertEqual(event.action, ActivityEvent.Action.STATUS_CHANGED)
                        self.assertEqual(event.old_value, old_status)
                        self.assertEqual(event.new_value, new_status)
                    else:
                        self.assertEqual(response.status_code, 400)
                        self.assertEqual(self.incident.status, old_status)
                        self.assertFalse(ActivityEvent.objects.filter(incident=self.incident).exists())

    def test_each_management_role_can_change_status(self):
        for user in (self.responder, self.team_lead, self.administrator):
            with self.subTest(role=user.role):
                self.authenticate(user)
                response = self.status_patch(self.incident, Incident.Status.TRIAGED)
                self.assertEqual(response.status_code, 200)
                self.incident.refresh_from_db()
                self.assertEqual(self.incident.status, Incident.Status.TRIAGED)
                Incident.objects.filter(pk=self.incident.pk).update(status=Incident.Status.NEW)
                ActivityEvent.objects.filter(incident=self.incident).delete()

    def test_management_roles_can_set_each_priority_and_invalid_values_are_rejected(self):
        for user in (self.responder, self.team_lead, self.administrator):
            with self.subTest(role=user.role):
                self.authenticate(user)
                for priority, _label in Incident.Priority.choices:
                    response = self.client.patch(
                        f"/api/incidents/{self.incident.pk}/priority/",
                        {"priority": priority},
                        format="json",
                    )
                    self.assertEqual(response.status_code, 200)
                    self.incident.refresh_from_db()
                    self.assertEqual(self.incident.priority, priority)

        self.authenticate()
        count_before = ActivityEvent.objects.filter(incident=self.incident).count()
        invalid = self.client.patch(
            f"/api/incidents/{self.incident.pk}/priority/",
            {"priority": "URGENT"},
            format="json",
        )
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(
            ActivityEvent.objects.filter(incident=self.incident).count(),
            count_before,
        )

    def test_assignment_reassignment_and_unassignment_are_audited(self):
        self.authenticate()
        url = f"/api/incidents/{self.incident.pk}/assignment/"

        first = self.client.patch(url, {"assigned_responder": self.responder.pk}, format="json")
        self.assertEqual(first.status_code, 200)
        self.incident.refresh_from_db()
        self.assertEqual(self.incident.assigned_responder, self.responder)
        event = ActivityEvent.objects.latest("pk")
        self.assertEqual(event.action, ActivityEvent.Action.ASSIGNMENT_CHANGED)
        self.assertIsNone(event.old_value)
        self.assertEqual(event.new_value, {"id": self.responder.pk, "username": self.responder.username})
        self.assertEqual(event.actor, self.responder)
        self.assertEqual(event.incident, self.incident)
        self.assertIsNotNone(event.created_at.tzinfo)

        self.authenticate(self.team_lead)
        second = self.client.patch(url, {"assigned_responder": self.other_responder.pk}, format="json")
        self.assertEqual(second.status_code, 200)
        reassignment = ActivityEvent.objects.latest("pk")
        self.assertEqual(reassignment.old_value["id"], self.responder.pk)
        self.assertEqual(reassignment.new_value["id"], self.other_responder.pk)

        self.authenticate(self.administrator)
        unassigned = self.client.patch(url, {"assigned_responder": None}, format="json")
        self.assertEqual(unassigned.status_code, 200)
        self.incident.refresh_from_db()
        self.assertIsNone(self.incident.assigned_responder)
        unassignment = ActivityEvent.objects.latest("pk")
        self.assertEqual(unassignment.old_value["id"], self.other_responder.pk)
        self.assertIsNone(unassignment.new_value)

    def test_assignment_rejects_employee_inactive_and_nonexistent_ids(self):
        self.authenticate()
        url = f"/api/incidents/{self.incident.pk}/assignment/"

        employee = User.objects.create_user(
            username="employee.assignee",
            password="test-password-8",
            role=User.Role.EMPLOYEE,
        )
        for user_id in (employee.pk, self.inactive_responder.pk, 999999):
            with self.subTest(user_id=user_id):
                response = self.client.patch(
                    url,
                    {"assigned_responder": user_id},
                    format="json",
                )
                self.assertEqual(response.status_code, 400)
                self.incident.refresh_from_db()
                self.assertIsNone(self.incident.assigned_responder)
        self.assertFalse(ActivityEvent.objects.filter(incident=self.incident).exists())

    def test_employee_cannot_perform_management_actions(self):
        self.authenticate(self.employee)
        endpoints = (
            ("status", {"status": Incident.Status.TRIAGED}),
            ("priority", {"priority": Incident.Priority.HIGH}),
            ("assignment", {"assigned_responder": self.responder.pk}),
        )
        for endpoint, payload in endpoints:
            with self.subTest(endpoint=endpoint):
                response = self.client.patch(
                    f"/api/incidents/{self.incident.pk}/{endpoint}/",
                    payload,
                    format="json",
                )
                self.assertEqual(response.status_code, 403)
        self.incident.refresh_from_db()
        self.assertEqual(self.incident.status, Incident.Status.NEW)
        self.assertEqual(self.incident.priority, Incident.Priority.MEDIUM)
        self.assertIsNone(self.incident.assigned_responder)
        self.assertFalse(ActivityEvent.objects.filter(incident=self.incident).exists())

    def test_unauthenticated_requests_return_401_and_csrf_is_required(self):
        self.client.logout()
        for endpoint, payload in (
            ("status", {"status": Incident.Status.TRIAGED}),
            ("priority", {"priority": Incident.Priority.HIGH}),
            ("assignment", {"assigned_responder": self.responder.pk}),
        ):
            with self.subTest(endpoint=endpoint):
                response = self.client.patch(
                    f"/api/incidents/{self.incident.pk}/{endpoint}/",
                    payload,
                    format="json",
                )
                self.assertEqual(response.status_code, 401)

        csrf_client = APIClient(enforce_csrf_checks=True)
        csrf_client.force_login(self.responder)
        rejected = csrf_client.patch(
            f"/api/incidents/{self.incident.pk}/status/",
            {"status": Incident.Status.TRIAGED},
            format="json",
        )
        self.assertEqual(rejected.status_code, 403)
        token = csrf_client.get("/api/auth/csrf/").json()["csrfToken"]
        accepted = csrf_client.patch(
            f"/api/incidents/{self.incident.pk}/status/",
            {"status": Incident.Status.TRIAGED},
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(accepted.status_code, 200)

    def test_activity_history_is_visible_read_only_and_scoped(self):
        other_incident = self.make_incident(self.other_employee)
        self.authenticate()
        response = self.status_patch(self.incident, Incident.Status.TRIAGED)
        self.assertEqual(response.status_code, 200)

        history = self.client.get(f"/api/incidents/{self.incident.pk}/activity/")
        self.assertEqual(history.status_code, 200)
        self.assertEqual(len(history.json()), 1)
        self.assertEqual(history.json()[0]["actor"], self.responder.username)
        self.assertEqual(history.json()[0]["old_value"], Incident.Status.NEW)
        self.assertEqual(history.json()[0]["new_value"], Incident.Status.TRIAGED)
        self.assertEqual(
            self.client.get(f"/api/incidents/{other_incident.pk}/activity/").status_code,
            200,
        )

        for method in ("post", "patch", "delete"):
            with self.subTest(method=method):
                request = getattr(self.client, method)
                result = request(
                    f"/api/incidents/{self.incident.pk}/activity/",
                    {"actor": self.employee.pk},
                    format="json",
                )
                self.assertEqual(result.status_code, 405)

        event = ActivityEvent.objects.get(incident=self.incident)
        event.action = ActivityEvent.Action.PRIORITY_CHANGED
        with self.assertRaises(ValidationError):
            event.save()
        with self.assertRaises(ValidationError):
            event.delete()

    def test_incident_with_activity_history_cannot_be_deleted(self):
        self.authenticate()
        response = self.status_patch(self.incident, Incident.Status.TRIAGED)
        self.assertEqual(response.status_code, 200)
        event_id = ActivityEvent.objects.get(incident=self.incident).pk

        with self.assertRaises(ProtectedError):
            self.incident.delete()

        self.assertTrue(Incident.objects.filter(pk=self.incident.pk).exists())
        self.assertTrue(ActivityEvent.objects.filter(pk=event_id, incident=self.incident).exists())

    def test_no_op_updates_do_not_change_timestamp_or_create_events(self):
        self.authenticate()
        original_updated_at = self.incident.updated_at
        requests = (
            ("status", {"status": self.incident.status}),
            ("priority", {"priority": self.incident.priority}),
            ("assignment", {"assigned_responder": None}),
        )
        for endpoint, payload in requests:
            response = self.client.patch(
                f"/api/incidents/{self.incident.pk}/{endpoint}/",
                payload,
                format="json",
            )
            self.assertEqual(response.status_code, 200)
        self.incident.refresh_from_db()
        self.assertEqual(self.incident.updated_at, original_updated_at)
        self.assertFalse(ActivityEvent.objects.filter(incident=self.incident).exists())

    def test_activity_creation_failure_rolls_back_incident_mutation(self):
        self.authenticate()
        with patch(
            "incidents.services.ActivityEvent.objects.create",
            side_effect=RuntimeError("synthetic activity persistence failure"),
        ):
            with self.assertRaises(RuntimeError):
                self.status_patch(self.incident, Incident.Status.TRIAGED)

        self.incident.refresh_from_db()
        self.assertEqual(self.incident.status, Incident.Status.NEW)
        self.assertFalse(ActivityEvent.objects.filter(incident=self.incident).exists())

    def test_employee_activity_and_management_direct_id_scope_is_preserved(self):
        other_incident = self.make_incident(self.other_employee)
        self.authenticate(self.employee)
        self.assertEqual(
            self.client.get(f"/api/incidents/{self.incident.pk}/activity/").status_code,
            200,
        )
        self.assertEqual(
            self.client.get(f"/api/incidents/{other_incident.pk}/activity/").status_code,
            404,
        )
        self.assertEqual(
            self.status_patch(other_incident, Incident.Status.TRIAGED).status_code,
            403,
        )
