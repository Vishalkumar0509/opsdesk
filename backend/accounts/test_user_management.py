from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from .models import User


@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class UserManagementAPITests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="casey.admin", password="fictional-password", role=User.Role.ADMINISTRATOR,
        )
        self.employee = User.objects.create_user(
            username="morgan.employee", password="fictional-password", role=User.Role.EMPLOYEE,
        )
        self.client = APIClient()

    def authenticate(self, user):
        self.client.force_authenticate(user=user)

    def test_only_administrator_can_access_user_management(self):
        for role in (User.Role.EMPLOYEE, User.Role.RESPONDER, User.Role.TEAM_LEAD, "UNRECOGNIZED"):
            user = User.objects.create_user(
                username=f"denied.{role.lower()}", password="fictional-password", role=role,
            )
            with self.subTest(role=role):
                self.authenticate(user)
                self.assertEqual(self.client.get("/api/users/").status_code, 403)
                self.assertEqual(
                    self.client.post("/api/users/", {"username": "blocked", "password": "safe-password", "role": "EMPLOYEE"}, format="json").status_code,
                    403,
                )
                self.assertEqual(
                    self.client.patch(f"/api/users/{self.employee.pk}/", {"is_active": False}, format="json").status_code,
                    403,
                )
                self.assertEqual(
                    self.client.post(f"/api/users/{self.employee.pk}/password/", {"password": "safe-password"}, format="json").status_code,
                    403,
                )

    def test_anonymous_user_is_rejected(self):
        response = self.client.get("/api/users/")
        self.assertEqual(response.status_code, 401)

    def test_session_authentication_requires_csrf_for_user_creation(self):
        csrf_client = APIClient(enforce_csrf_checks=True)
        self.assertTrue(csrf_client.login(username=self.admin.username, password="fictional-password"))
        payload = {"username": "csrf.created", "password": "fictional-new-password", "role": "EMPLOYEE"}

        rejected = csrf_client.post("/api/users/", payload, format="json")
        token_response = csrf_client.get("/api/auth/csrf/")
        token = token_response.json()["csrfToken"]
        accepted = csrf_client.post(
            "/api/users/", payload, format="json", HTTP_X_CSRFTOKEN=token,
        )

        self.assertEqual(rejected.status_code, 403)
        self.assertEqual(accepted.status_code, 201)

    def test_admin_list_exposes_profile_fields_but_never_password_data(self):
        self.authenticate(self.admin)
        response = self.client.get("/api/users/")

        self.assertEqual(response.status_code, 200)
        row = next(item for item in response.json() if item["id"] == self.admin.pk)
        self.assertEqual(
            set(row),
            {"id", "username", "first_name", "last_name", "email", "role", "is_active", "date_joined"},
        )
        self.assertNotIn("password", row)
        self.assertNotIn("password_hash", row)

    def test_admin_creates_user_with_hashed_password_and_selected_role(self):
        self.authenticate(self.admin)
        response = self.client.post(
            "/api/users/",
            {"username": "riley.responder", "password": "fictional-new-password", "role": "RESPONDER", "email": "riley@example.test"},
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["role"], User.Role.RESPONDER)
        self.assertNotIn("password", response.json())
        created = User.objects.get(username="riley.responder")
        self.assertTrue(created.check_password("fictional-new-password"))
        self.assertNotEqual(created.password, "fictional-new-password")

    def test_duplicate_username_and_invalid_role_are_validation_errors(self):
        self.authenticate(self.admin)
        duplicate = self.client.post(
            "/api/users/",
            {"username": self.employee.username, "password": "fictional-password", "role": "EMPLOYEE"},
            format="json",
        )
        invalid_role = self.client.post(
            "/api/users/",
            {"username": "new.user", "password": "fictional-password", "role": "ROOT"},
            format="json",
        )
        self.assertEqual(duplicate.status_code, 400)
        self.assertIn("username", duplicate.json())
        self.assertEqual(invalid_role.status_code, 400)
        self.assertIn("role", invalid_role.json())

    def test_role_is_required_when_creating_a_user(self):
        self.authenticate(self.admin)
        response = self.client.post(
            "/api/users/", {"username": "new.user", "password": "fictional-password"}, format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("role", response.json())

    def test_django_password_validators_reject_weak_passwords(self):
        self.authenticate(self.admin)
        create_response = self.client.post(
            "/api/users/",
            {"username": "new.user", "password": "12345678", "role": "EMPLOYEE"},
            format="json",
        )
        reset_response = self.client.post(
            f"/api/users/{self.employee.pk}/password/", {"password": "12345678"}, format="json",
        )
        self.assertEqual(create_response.status_code, 400)
        self.assertIn("password", create_response.json())
        self.assertEqual(reset_response.status_code, 400)
        self.assertIn("password", reset_response.json())

    def test_admin_can_update_role_and_active_status(self):
        self.authenticate(self.admin)
        response = self.client.patch(
            f"/api/users/{self.employee.pk}/",
            {"role": "RESPONDER", "is_active": False},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.employee.refresh_from_db()
        self.assertEqual(self.employee.role, User.Role.RESPONDER)
        self.assertFalse(self.employee.is_active)

        activated = self.client.patch(
            f"/api/users/{self.employee.pk}/", {"is_active": True}, format="json",
        )
        self.assertEqual(activated.status_code, 200)
        self.employee.refresh_from_db()
        self.assertTrue(self.employee.is_active)

    def test_admin_can_reset_password_without_returning_secret(self):
        self.authenticate(self.admin)
        response = self.client.post(
            f"/api/users/{self.employee.pk}/password/",
            {"password": "fictional-reset-password"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"detail": "Password reset successfully."})
        self.employee.refresh_from_db()
        self.assertTrue(self.employee.check_password("fictional-reset-password"))
        self.assertFalse(self.employee.check_password("fictional-password"))

    def test_self_deactivation_and_removing_last_active_admin_are_rejected(self):
        self.authenticate(self.admin)
        self_deactivation = self.client.patch(
            f"/api/users/{self.admin.pk}/", {"is_active": False}, format="json",
        )
        last_admin_demotion = self.client.patch(
            f"/api/users/{self.admin.pk}/", {"role": "EMPLOYEE"}, format="json",
        )

        self.assertEqual(self_deactivation.status_code, 400)
        self.assertEqual(last_admin_demotion.status_code, 400)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)
        self.assertEqual(self.admin.role, User.Role.ADMINISTRATOR)

    def test_an_admin_can_deactivate_one_of_multiple_active_administrators(self):
        other_admin = User.objects.create_user(
            username="taylor.admin", password="fictional-password", role=User.Role.ADMINISTRATOR,
        )
        self.authenticate(self.admin)
        response = self.client.patch(
            f"/api/users/{other_admin.pk}/", {"is_active": False}, format="json",
        )
        self.assertEqual(response.status_code, 200)
        other_admin.refresh_from_db()
        self.assertFalse(other_admin.is_active)
