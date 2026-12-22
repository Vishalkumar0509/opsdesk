from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from .models import User


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class RegistrationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.payload = {
            "username": "new.employee",
            "email": "new.employee@example.test",
            "password": "Strong-Unrelated-Password-948!",
        }

    def test_registration_creates_employee_and_starts_session(self):
        response = self.client.post(
            "/api/auth/register/", self.payload, format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["user"]["role"], User.Role.EMPLOYEE)
        self.assertNotIn("password", response.json()["user"])

        user = User.objects.get(username="new.employee")
        self.assertTrue(user.check_password(self.payload["password"]))
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

        me = self.client.get("/api/auth/me/")
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()["username"], "new.employee")

    def test_registration_cannot_assign_privileged_role(self):
        payload = {
            **self.payload,
            "role": "ADMINISTRATOR",
            "is_staff": True,
            "is_superuser": True,
        }
        response = self.client.post("/api/auth/register/", payload, format="json")

        self.assertEqual(response.status_code, 201)
        user = User.objects.get(username="new.employee")
        self.assertEqual(user.role, User.Role.EMPLOYEE)
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

    def test_duplicate_email_is_rejected_case_insensitively(self):
        User.objects.create_user(
            username="existing.employee",
            email=self.payload["email"],
            password="Existing-Password-948!",
        )
        response = self.client.post(
            "/api/auth/register/",
            {**self.payload, "email": self.payload["email"].upper()},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.json())

    def test_email_is_required(self):
        payload = {key: value for key, value in self.payload.items() if key != "email"}
        response = self.client.post("/api/auth/register/", payload, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.json())

    def test_weak_password_is_rejected(self):
        response = self.client.post(
            "/api/auth/register/",
            {**self.payload, "password": "12345678"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("password", response.json())
        self.assertFalse(User.objects.filter(username="new.employee").exists())

    def test_registration_requires_csrf(self):
        client = APIClient(enforce_csrf_checks=True)
        rejected = client.post("/api/auth/register/", self.payload, format="json")
        self.assertEqual(rejected.status_code, 403)

        token_response = client.get("/api/auth/csrf/")
        token = token_response.json()["csrfToken"]
        accepted = client.post(
            "/api/auth/register/",
            self.payload,
            format="json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(accepted.status_code, 201)
