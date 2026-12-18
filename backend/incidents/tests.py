import json
from unittest.mock import patch

from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from accounts.models import User
from .models import Incident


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
