import os
import json
from pathlib import Path
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured


BASE_DIR = Path(__file__).resolve().parent.parent
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"

_DEVELOPMENT_SECRET_KEY = "local-only-not-for-deployment"
_DEVELOPMENT_POSTGRES_PASSWORD = "opsdesk_local_only"
_MIN_PRODUCTION_SECRET_LENGTH = 50
_MIN_PRODUCTION_SECRET_UNIQUE_CHARACTERS = 16


def _configured_secret_key():
    secret_key = os.environ.get("DJANGO_SECRET_KEY")
    if DEBUG:
        return os.environ.get("DJANGO_SECRET_KEY", _DEVELOPMENT_SECRET_KEY)

    if not secret_key or not secret_key.strip():
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY must be explicitly set when DJANGO_DEBUG=0."
        )
    if (
        len(secret_key) < _MIN_PRODUCTION_SECRET_LENGTH
        or len(set(secret_key)) < _MIN_PRODUCTION_SECRET_UNIQUE_CHARACTERS
    ):
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY must be at least 50 characters and contain at least "
            "16 distinct characters when DJANGO_DEBUG=0. Generate a random key with "
            "Django's get_random_secret_key()."
        )
    return secret_key


SECRET_KEY = _configured_secret_key()
ALLOWED_HOSTS = os.environ.get(
    "DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,backend"
).split(",")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "accounts",
    "incidents",
    "health",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]
WSGI_APPLICATION = "config.wsgi.application"

AUTH_USER_MODEL = "accounts.User"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LOGIN_URL = "/admin/login/"
LOGIN_REDIRECT_URL = "/admin/"
LOGOUT_REDIRECT_URL = "/admin/login/"

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "accounts.authentication.APIOrSessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
}

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = not DEBUG

if not DEBUG:
    _configured_hosts = [
        host.strip()
        for host in os.environ.get("DJANGO_ALLOWED_HOSTS", "").split(",")
        if host.strip()
    ]
    if not _configured_hosts or "*" in _configured_hosts:
        raise ImproperlyConfigured(
            "DJANGO_ALLOWED_HOSTS must contain explicit hosts when DJANGO_DEBUG=0."
        )
    ALLOWED_HOSTS = _configured_hosts

    _configured_csrf_origins = [
        origin.strip()
        for origin in os.environ.get("CSRF_TRUSTED_ORIGINS", "").split(",")
        if origin.strip()
    ]
    if not _configured_csrf_origins:
        raise ImproperlyConfigured(
            "CSRF_TRUSTED_ORIGINS must contain HTTPS origins when DJANGO_DEBUG=0."
        )
    for _origin in _configured_csrf_origins:
        _parsed_origin = urlsplit(_origin)
        if (
            _parsed_origin.scheme != "https"
            or not _parsed_origin.netloc
            or _parsed_origin.path not in ("", "/")
            or _parsed_origin.query
            or _parsed_origin.fragment
        ):
            raise ImproperlyConfigured(
                "CSRF_TRUSTED_ORIGINS must contain HTTPS origins without paths when DJANGO_DEBUG=0."
            )
    CSRF_TRUSTED_ORIGINS = _configured_csrf_origins

    SECURE_SSL_REDIRECT = True
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_HSTS_SECONDS = int(os.environ.get("DJANGO_SECURE_HSTS_SECONDS", "3600"))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = False
    SECURE_HSTS_PRELOAD = False
    SECURE_CONTENT_TYPE_NOSNIFF = True
    STATIC_URL = "/static/"

    _postgres_password = os.environ.get("POSTGRES_PASSWORD")
    if not _postgres_password or not _postgres_password.strip():
        raise ImproperlyConfigured(
            "POSTGRES_PASSWORD must be explicitly set when DJANGO_DEBUG=0."
        )
    if _postgres_password == _DEVELOPMENT_POSTGRES_PASSWORD:
        raise ImproperlyConfigured(
            "POSTGRES_PASSWORD must not use the local development fallback when DJANGO_DEBUG=0."
        )
else:
    CSRF_TRUSTED_ORIGINS = [
        origin
        for origin in os.environ.get("CSRF_TRUSTED_ORIGINS", "").split(",")
        if origin
    ]
    SECURE_SSL_REDIRECT = False
    SECURE_HSTS_SECONDS = 0
    STATIC_URL = "static/"

STATIC_ROOT = BASE_DIR / "staticfiles"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("POSTGRES_DB", "opsdesk"),
        "USER": os.environ.get("POSTGRES_USER", "opsdesk"),
        "PASSWORD": os.environ.get(
            "POSTGRES_PASSWORD", _DEVELOPMENT_POSTGRES_PASSWORD if DEBUG else ""
        ),
        "HOST": os.environ.get("POSTGRES_HOST", "127.0.0.1"),
        "PORT": os.environ.get("POSTGRES_PORT", "5432"),
        "CONN_MAX_AGE": 60,
        "OPTIONS": {
            "sslmode": "require",
            "sslcertmode": "disable",
        } if not DEBUG else {},
    }
}

_DEFAULT_OPSDESK_SLA_TARGETS = {
    "CRITICAL": {"response_seconds": 900, "resolution_seconds": 14400},
    "HIGH": {"response_seconds": 3600, "resolution_seconds": 28800},
    "MEDIUM": {"response_seconds": 14400, "resolution_seconds": 86400},
    "LOW": {"response_seconds": 28800, "resolution_seconds": 259200},
}
_sla_targets_env = os.environ.get("OPSDESK_SLA_TARGETS")
OPSDESK_SLA_TARGETS = json.loads(_sla_targets_env) if _sla_targets_env else _DEFAULT_OPSDESK_SLA_TARGETS

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
