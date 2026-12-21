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
    'secure_ssl_redirect': settings.SECURE_SSL_REDIRECT,
    'secure_proxy_ssl_header': getattr(settings, 'SECURE_PROXY_SSL_HEADER', None),
    'hsts_seconds': settings.SECURE_HSTS_SECONDS,
    'allowed_hosts': settings.ALLOWED_HOSTS,
    'csrf_trusted_origins': settings.CSRF_TRUSTED_ORIGINS,
    'static_url': settings.STATIC_URL,
    'static_root': str(settings.STATIC_ROOT),
}))
"""


class ProductionConfigurationTests(SimpleTestCase):
    def load_settings(
        self,
        *,
        debug,
        secret_key=None,
        postgres_password=None,
        allowed_hosts=None,
        csrf_origins=None,
    ):
        environment = os.environ.copy()
        for name in (
            "DJANGO_DEBUG",
            "DJANGO_SECRET_KEY",
            "POSTGRES_PASSWORD",
            "DJANGO_ALLOWED_HOSTS",
            "CSRF_TRUSTED_ORIGINS",
        ):
            environment.pop(name, None)
        environment["DJANGO_DEBUG"] = "1" if debug else "0"
        if secret_key is not None:
            environment["DJANGO_SECRET_KEY"] = secret_key
        if postgres_password is not None:
            environment["POSTGRES_PASSWORD"] = postgres_password
        if not debug and allowed_hosts is None:
            allowed_hosts = "opsdesk.example.test"
        if not debug and csrf_origins is None:
            csrf_origins = "https://opsdesk.example.test"
        if allowed_hosts is not None:
            environment["DJANGO_ALLOWED_HOSTS"] = allowed_hosts
        if csrf_origins is not None:
            environment["CSRF_TRUSTED_ORIGINS"] = csrf_origins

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

    def test_production_requires_explicit_hosts_and_https_csrf_origins(self):
        for allowed_hosts, csrf_origins, expected_message in (
            ("", "https://opsdesk.example.test", "DJANGO_ALLOWED_HOSTS must contain explicit hosts"),
            ("opsdesk.example.test", "http://opsdesk.example.test", "CSRF_TRUSTED_ORIGINS must contain HTTPS origins"),
        ):
            with self.subTest(allowed_hosts=allowed_hosts, csrf_origins=csrf_origins):
                result = self.load_settings(
                    debug=False,
                    secret_key=STRONG_SECRET_KEY,
                    postgres_password="production-db-passphrase",
                    allowed_hosts=allowed_hosts,
                    csrf_origins=csrf_origins,
                )
                self.assertNotEqual(result.returncode, 0)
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
        self.assertTrue(configuration["secure_ssl_redirect"])
        self.assertEqual(configuration["secure_proxy_ssl_header"], ["HTTP_X_FORWARDED_PROTO", "https"])
        self.assertEqual(configuration["hsts_seconds"], 3600)
        self.assertEqual(configuration["allowed_hosts"], ["opsdesk.example.test"])
        self.assertEqual(configuration["csrf_trusted_origins"], ["https://opsdesk.example.test"])
        self.assertEqual(configuration["static_url"], "/static/")
        self.assertTrue(configuration["static_root"].endswith("staticfiles"))

    def test_local_development_fallbacks_and_cookie_defaults_are_preserved(self):
        result = self.load_settings(debug=True)

        self.assertEqual(result.returncode, 0, result.stderr)
        configuration = json.loads(result.stdout)
        self.assertEqual(configuration["secret_key"], "local-only-not-for-deployment")
        self.assertEqual(configuration["database_password"], "opsdesk_local_only")
        self.assertFalse(configuration["session_cookie_secure"])
        self.assertFalse(configuration["csrf_cookie_secure"])
        self.assertFalse(configuration["secure_ssl_redirect"])
        self.assertEqual(configuration["hsts_seconds"], 0)
        self.assertEqual(configuration["static_url"], "static/")
