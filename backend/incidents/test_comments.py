from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from accounts.models import User
from .models import ActivityEvent, Incident, IncidentComment


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class IncidentCommentAPITests(TestCase):
    def setUp(self):
        self.employee = User.objects.create_user(
            username="jamie.commenter", password="fictional-password", role=User.Role.EMPLOYEE,
        )
        self.other_employee = User.objects.create_user(
            username="pat.commenter", password="fictional-password", role=User.Role.EMPLOYEE,
        )
        self.responder = User.objects.create_user(
            username="riley.commenter", password="fictional-password", role=User.Role.RESPONDER,
        )
        self.team_lead = User.objects.create_user(
            username="alex.commenter", password="fictional-password", role=User.Role.TEAM_LEAD,
        )
        self.administrator = User.objects.create_user(
            username="drew.commenter", password="fictional-password", role=User.Role.ADMINISTRATOR,
        )
        self.own_incident = self.make_incident(self.employee)
        self.other_incident = self.make_incident(self.other_employee)
        self.client = APIClient()

    @staticmethod
    def make_incident(reporter):
        return Incident.objects.create(
            title="Shared drive access fails",
            description="A fictional employee cannot access a team folder.",
            category="Access",
            reporter=reporter,
        )

    @staticmethod
    def payload(**overrides):
        body = {"body": "I can reproduce this issue on the shared workstation."}
        body.update(overrides)
        return body

    def authenticate(self, user):
        self.client.force_authenticate(user=user)

    def test_employee_can_create_public_comment_with_server_attributed_author_and_event(self):
        self.authenticate(self.employee)

        response = self.client.post(
            f"/api/incidents/{self.own_incident.pk}/comments/",
            self.payload(),
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(set(response.json()), {"id", "author", "body", "created_at"})
        self.assertEqual(response.json()["author"], self.employee.username)
        self.assertEqual(response.json()["body"], self.payload()["body"])
        self.assertIsNotNone(response.json()["created_at"])
        comment = IncidentComment.objects.get(pk=response.json()["id"])
        self.assertEqual(comment.incident, self.own_incident)
        self.assertEqual(comment.author, self.employee)
        self.assertIsNotNone(comment.created_at.tzinfo)

        event = ActivityEvent.objects.get(incident=self.own_incident)
        self.assertEqual(event.actor, self.employee)
        self.assertEqual(event.action, ActivityEvent.Action.COMMENT_ADDED)
        self.assertEqual(event.new_value, {"comment_id": comment.pk, "body": comment.body})

    def test_comment_list_returns_public_comments_oldest_first(self):
        earlier = IncidentComment.objects.create(
            incident=self.own_incident, author=self.employee, body="First public update.",
        )
        later = IncidentComment.objects.create(
            incident=self.own_incident, author=self.responder, body="Second public update.",
        )
        self.authenticate(self.employee)

        response = self.client.get(f"/api/incidents/{self.own_incident.pk}/comments/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual([item["id"] for item in response.json()], [earlier.pk, later.pk])
        self.assertEqual(response.json()[0]["author"], self.employee.username)
        self.assertEqual(response.json()[1]["author"], self.responder.username)
        self.assertEqual(response.json()[0]["body"], earlier.body)
        self.assertIn("created_at", response.json()[0])

    def test_blank_and_whitespace_comments_are_rejected_without_history(self):
        self.authenticate(self.employee)
        for body in ("", "   \t\n  "):
            with self.subTest(body=repr(body)):
                response = self.client.post(
                    f"/api/incidents/{self.own_incident.pk}/comments/",
                    {"body": body},
                    format="json",
                )
                self.assertEqual(response.status_code, 400)
                self.assertIn("body", response.json())
        self.assertFalse(IncidentComment.objects.filter(incident=self.own_incident).exists())
        self.assertFalse(ActivityEvent.objects.filter(incident=self.own_incident).exists())

    def test_client_cannot_supply_author_incident_or_creation_timestamp(self):
        self.authenticate(self.employee)
        response = self.client.post(
            f"/api/incidents/{self.own_incident.pk}/comments/",
            self.payload(
                author=self.other_employee.username,
                incident=self.other_incident.pk,
                created_at="2000-01-01T00:00:00Z",
            ),
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertTrue({"author", "incident", "created_at"}.issubset(response.json()))
        self.assertFalse(IncidentComment.objects.exists())

    def test_anonymous_users_cannot_list_or_post_comments(self):
        list_response = self.client.get(f"/api/incidents/{self.own_incident.pk}/comments/")
        post_response = self.client.post(
            f"/api/incidents/{self.own_incident.pk}/comments/", self.payload(), format="json",
        )

        self.assertEqual(list_response.status_code, 401)
        self.assertEqual(post_response.status_code, 401)

    def test_employee_can_comment_on_own_incident_but_cannot_read_or_comment_on_another(self):
        self.authenticate(self.employee)

        own = self.client.post(
            f"/api/incidents/{self.own_incident.pk}/comments/", self.payload(), format="json",
        )
        other_list = self.client.get(f"/api/incidents/{self.other_incident.pk}/comments/")
        other_post = self.client.post(
            f"/api/incidents/{self.other_incident.pk}/comments/", self.payload(), format="json",
        )

        self.assertEqual(own.status_code, 201)
        self.assertEqual(other_list.status_code, 404)
        self.assertEqual(other_post.status_code, 404)
        self.assertEqual(IncidentComment.objects.count(), 1)
        self.assertEqual(IncidentComment.objects.get().incident, self.own_incident)

    def test_responder_team_lead_and_administrator_keep_existing_incident_visibility(self):
        IncidentComment.objects.create(
            incident=self.other_incident, author=self.other_employee, body="Existing public comment.",
        )
        for user in (self.responder, self.team_lead, self.administrator):
            with self.subTest(role=user.role):
                self.authenticate(user)
                listed = self.client.get(f"/api/incidents/{self.other_incident.pk}/comments/")
                posted = self.client.post(
                    f"/api/incidents/{self.other_incident.pk}/comments/",
                    self.payload(body=f"Public update from {user.role}."),
                    format="json",
                )
                self.assertEqual(listed.status_code, 200)
                self.assertEqual(posted.status_code, 201)
                self.assertEqual(posted.json()["author"], user.username)

    def test_session_post_requires_csrf_and_accepts_bootstrapped_token(self):
        client = APIClient(enforce_csrf_checks=True)
        client.force_login(self.employee)
        url = f"/api/incidents/{self.own_incident.pk}/comments/"

        rejected = client.post(url, self.payload(), format="json")
        self.assertEqual(rejected.status_code, 403)

        token = client.get("/api/auth/csrf/").json()["csrfToken"]
        accepted = client.post(url, self.payload(), format="json", HTTP_X_CSRFTOKEN=token)
        self.assertEqual(accepted.status_code, 201)

    def test_comments_cannot_be_updated_or_deleted_through_api_or_model(self):
        comment = IncidentComment.objects.create(
            incident=self.own_incident, author=self.employee, body="Permanent public history.",
        )
        self.authenticate(self.responder)
        url = f"/api/incidents/{self.own_incident.pk}/comments/"

        for response in (
            self.client.patch(url, {"body": "Edited"}, format="json"),
            self.client.put(url, {"body": "Edited"}, format="json"),
            self.client.delete(url),
        ):
            self.assertEqual(response.status_code, 405)

        comment.body = "Edited through ORM."
        with self.assertRaises(ValidationError):
            comment.save()
        with self.assertRaises(ValidationError):
            comment.delete()
        comment.refresh_from_db()
        self.assertEqual(comment.body, "Permanent public history.")
