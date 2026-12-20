import json
import os
import subprocess
import sys
from pathlib import Path

from django.test import SimpleTestCase


BACKEND_ROOT = Path(__file__).resolve().parents[1]
STRONG_SECRET_KEY = "A1b2C3d4E5f6G7h8I9j0K1l2M3n4O5p6Q7r8S9t0U1v2W3x4Y5z6!@#$%^&*"
SETTINGS_PROBE = """
import json
from config import settings
print(json.dumps({
    'secret_key': settings.SECRET_KEY,
    'database_password': settings.DATABASES['default']['PASSWORD'],
    'session_cookie_secure': settings.SESSION_COOKIE_SECURE,
    'csrf_cookie_secure': settings.CSRF_COOKIE_SECURE,
}))
"""


class ProductionConfigurationTests(SimpleTestCase):
    def load_settings(self, *, debug, secret_key=None, postgres_password=None):
        environment = os.environ.copy()
        for name in ("DJANGO_DEBUG", "DJANGO_SECRET_KEY", "POSTGRES_PASSWORD"):
            environment.pop(name, None)
        environment["DJANGO_DEBUG"] = "1" if debug else "0"
        if secret_key is not None:
            environment["DJANGO_SECRET_KEY"] = secret_key
        if postgres_password is not None:
            environment["POSTGRES_PASSWORD"] = postgres_password

        return subprocess.run(
            [sys.executable, "-c", SETTINGS_PROBE],
            cwd=BACKEND_ROOT,
            env=environment,
            capture_output=True,
            text=True,
        )

    def test_production_requires_an_explicit_secret_key(self):
        result = self.load_settings(debug=False, postgres_password="production-db-passphrase")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(
            "DJANGO_SECRET_KEY must be explicitly set when DJANGO_DEBUG=0",
            result.stderr,
        )

    def test_production_rejects_short_or_low_diversity_secret_keys(self):
        for weak_key in ("too-short", "A" * 64):
            with self.subTest(weak_key=weak_key):
                result = self.load_settings(
                    debug=False,
                    secret_key=weak_key,
                    postgres_password="production-db-passphrase",
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("at least 50 characters", result.stderr)

    def test_production_requires_an_explicit_nonempty_postgres_password(self):
        for password in (None, "", "   ", "opsdesk_local_only"):
            with self.subTest(password=password):
                result = self.load_settings(debug=False, secret_key=STRONG_SECRET_KEY, postgres_password=password)
                self.assertNotEqual(result.returncode, 0)
                expected_message = (
                    "POSTGRES_PASSWORD must not use the local development fallback"
                    if password == "opsdesk_local_only"
                    else "POSTGRES_PASSWORD must be explicitly set when DJANGO_DEBUG=0"
                )
                self.assertIn(expected_message, result.stderr)

    def test_valid_production_configuration_uses_explicit_values_and_secure_cookies(self):
        result = self.load_settings(
            debug=False,
            secret_key=STRONG_SECRET_KEY,
            postgres_password="production-db-passphrase",
        )

        self.assertEqual(result.returncode, 0, result.stderr)
        configuration = json.loads(result.stdout)
        self.assertEqual(configuration["secret_key"], STRONG_SECRET_KEY)
        self.assertEqual(configuration["database_password"], "production-db-passphrase")
        self.assertTrue(configuration["session_cookie_secure"])
        self.assertTrue(configuration["csrf_cookie_secure"])

    def test_local_development_fallbacks_and_cookie_defaults_are_preserved(self):
        result = self.load_settings(debug=True)

        self.assertEqual(result.returncode, 0, result.stderr)
        configuration = json.loads(result.stdout)
        self.assertEqual(configuration["secret_key"], "local-only-not-for-deployment")
        self.assertEqual(configuration["database_password"], "opsdesk_local_only")
        self.assertFalse(configuration["session_cookie_secure"])
        self.assertFalse(configuration["csrf_cookie_secure"])
