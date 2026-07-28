"""
Base settings shared by every environment. Environment-specific settings
(development.py, production.py) import * from this module and override
what differs.
"""

from datetime import timedelta
from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()
environ.Env.read_env(str(BASE_DIR / ".env"))

SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env.bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=[])

INSTALLED_APPS = [
    # Channels' runserver replacement must be listed before staticfiles.
    "daphne",
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.gis",
    # Third-party
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    "django_filters",
    "drf_spectacular",
    "channels",
    "django_celery_beat",
    "django_otp",
    "django_otp.plugins.otp_totp",
    # Local apps
    "apps.accounts",
    "apps.audit",
    "apps.gis",
    "apps.towers",
    "apps.devices",
    "apps.telemetry",
    "apps.analytics",
    "apps.optimization",
    "apps.automation",
    "apps.dashboard",
    "apps.reports",
    "apps.notifications",
    "apps.customers",
    "apps.api",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django_otp.middleware.OTPMiddleware",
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
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

AUTH_USER_MODEL = "accounts.User"

DATABASES = {
    "default": {
        "ENGINE": "django.contrib.gis.db.backends.postgis",
        "NAME": env("POSTGRES_DB", default="awnos"),
        "USER": env("POSTGRES_USER", default="awnos"),
        "PASSWORD": env("POSTGRES_PASSWORD", default="awnos"),
        "HOST": env("POSTGRES_HOST", default="db"),
        "PORT": env("POSTGRES_PORT", default="5432"),
        "CONN_MAX_AGE": 60,
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------------------
# Django REST Framework
# ---------------------------------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": ("rest_framework.permissions.IsAuthenticated",),
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 25,
    "DEFAULT_FILTER_BACKENDS": (
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ),
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_VERSIONING_CLASS": "rest_framework.versioning.URLPathVersioning",
    "DEFAULT_VERSION": "v1",
    "ALLOWED_VERSIONS": ("v1",),
    "DEFAULT_THROTTLE_CLASSES": ("rest_framework.throttling.ScopedRateThrottle",),
    "DEFAULT_THROTTLE_RATES": {
        "auth": "10/min",
        "password_reset": "5/hour",
    },
    "TEST_REQUEST_DEFAULT_FORMAT": "json",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "AWNOS API",
    "DESCRIPTION": (
        "AI-Powered Autonomous Wireless Network Optimization Platform — "
        "REST API for network telemetry, analytics, optimization and automation."
    ),
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SCHEMA_PATH_PREFIX": r"/api/v[0-9]+",
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=env.int("JWT_ACCESS_TOKEN_LIFETIME_MINUTES", default=15)),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=env.int("JWT_REFRESH_TOKEN_LIFETIME_DAYS", default=7)),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
}

# ---------------------------------------------------------------------------
# CORS
# ---------------------------------------------------------------------------
CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=[])

# ---------------------------------------------------------------------------
# Celery
# ---------------------------------------------------------------------------
REDIS_URL = env("REDIS_URL", default="redis://redis:6379/0")

CELERY_BROKER_URL = REDIS_URL
CELERY_RESULT_BACKEND = REDIS_URL
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = TIME_ZONE
CELERY_BEAT_SCHEDULER = "django_celery_beat.schedulers:DatabaseScheduler"

# ---------------------------------------------------------------------------
# Channels
# ---------------------------------------------------------------------------
CHANNEL_LAYERS = {
    "default": {
        "BACKEND": "channels_redis.core.RedisChannelLayer",
        "CONFIG": {"hosts": [REDIS_URL]},
    }
}

# ---------------------------------------------------------------------------
# Email
# ---------------------------------------------------------------------------
EMAIL_BACKEND = env("EMAIL_BACKEND", default="django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = env("EMAIL_HOST", default="")
EMAIL_PORT = env.int("EMAIL_PORT", default=587)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=True)
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="noreply@awnos.local")

# Used to build links (e.g. password reset) that point at the React app.
FRONTEND_URL = env("FRONTEND_URL", default="http://localhost:5173")

# ---------------------------------------------------------------------------
# MFA (django-otp)
# ---------------------------------------------------------------------------
OTP_TOTP_ISSUER = env("MFA_ISSUER_NAME", default="AWNOS")

# ---------------------------------------------------------------------------
# AirControl integration (devices app) — credentials supplied via env at
# deploy time. See apps/devices/integrations/airControl for the connector.
# ---------------------------------------------------------------------------
AIRCONTROL_BASE_URL = env("AIRCONTROL_BASE_URL", default="")
AIRCONTROL_AUTH_MODE = env("AIRCONTROL_AUTH_MODE", default="api_key")  # api_key | session
AIRCONTROL_API_KEY = env("AIRCONTROL_API_KEY", default="")
AIRCONTROL_USERNAME = env("AIRCONTROL_USERNAME", default="")
AIRCONTROL_PASSWORD = env("AIRCONTROL_PASSWORD", default="")
AIRCONTROL_VERIFY_SSL = env.bool("AIRCONTROL_VERIFY_SSL", default=True)
AIRCONTROL_TIMEOUT_SECONDS = env.int("AIRCONTROL_TIMEOUT_SECONDS", default=15)
AIRCONTROL_TELEMETRY_POLL_INTERVAL_SECONDS = env.int(
    "AIRCONTROL_TELEMETRY_POLL_INTERVAL_SECONDS", default=300
)

# ---------------------------------------------------------------------------
# Telemetry collection (telemetry app) — SNMP/SSH are fallback collectors
# for devices AirControl doesn't cover. SSH credentials default to global
# (env-only) values here, but individual sectors with a different admin
# password can override them via `Sector.ssh_username`/`ssh_password`
# (apps/towers/models.py) — encrypted at rest via apps.towers.fields, not
# plaintext DB columns. See apps/telemetry/collectors/ssh.py.
# ---------------------------------------------------------------------------
SNMP_DEFAULT_COMMUNITY = env("SNMP_DEFAULT_COMMUNITY", default="public")
SNMP_PORT = env.int("SNMP_PORT", default=161)
SNMP_TIMEOUT_SECONDS = env.int("SNMP_TIMEOUT_SECONDS", default=5)

SSH_DEFAULT_USERNAME = env("SSH_DEFAULT_USERNAME", default="")
SSH_DEFAULT_PASSWORD = env("SSH_DEFAULT_PASSWORD", default="")
SSH_PORT = env.int("SSH_PORT", default=22)
SSH_TIMEOUT_SECONDS = env.int("SSH_TIMEOUT_SECONDS", default=10)

# Encrypts `Sector.ssh_username`/`ssh_password` at rest (apps/towers/fields.py).
# Generate one with:
#   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
# Only required if any sector actually sets a credential override — leaving
# it blank is fine for fleets using only the global SSH_DEFAULT_* above.
FIELD_ENCRYPTION_KEY = env("FIELD_ENCRYPTION_KEY", default="")

SNMP_SSH_TELEMETRY_POLL_INTERVAL_SECONDS = env.int(
    "SNMP_SSH_TELEMETRY_POLL_INTERVAL_SECONDS", default=300
)

# ---------------------------------------------------------------------------
# Automation (automation app) — pushing config changes to real radios is
# the single highest-risk action this platform performs. Automatic (no
# human approval) execution is OFF by default and, even when enabled,
# only ever applies to recommendations clearing the confidence/risk bar
# below. Reuses the same SSH_* credentials as the Phase 2 telemetry
# collector — same devices, same fleet-wide credentials.
# ---------------------------------------------------------------------------
AUTOMATION_ALLOW_AUTOMATIC_EXECUTION = env.bool("AUTOMATION_ALLOW_AUTOMATIC_EXECUTION", default=False)
AUTOMATION_AUTOMATIC_MIN_CONFIDENCE = env.float("AUTOMATION_AUTOMATIC_MIN_CONFIDENCE", default=0.85)
AUTOMATION_AUTOMATIC_MAX_RISK_LEVEL = env("AUTOMATION_AUTOMATIC_MAX_RISK_LEVEL", default="low")

# ---------------------------------------------------------------------------
# AI — OPENAI_API_KEY is unused legacy plumbing (Phase 3's analytics went
# with classical ML/heuristics instead, see apps.analytics). GEMINI_API_KEY
# powers the one real LLM integration: report narratives (apps.reports).
# ---------------------------------------------------------------------------
OPENAI_API_KEY = env("OPENAI_API_KEY", default="")
GEMINI_API_KEY = env("GEMINI_API_KEY", default="")
GEMINI_MODEL = env("GEMINI_MODEL", default="gemini-flash-latest")

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "verbose",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": "INFO",
    },
    "loggers": {
        "django": {"handlers": ["console"], "level": "INFO", "propagate": False},
        "apps": {"handlers": ["console"], "level": "INFO", "propagate": False},
    },
}
