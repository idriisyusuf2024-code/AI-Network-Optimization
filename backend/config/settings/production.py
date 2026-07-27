from .base import *  # noqa: F401,F403
from .base import env

DEBUG = False
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS")

CORS_ALLOW_ALL_ORIGINS = False

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
# Env-overridable (default True, the safe choice) so the production image
# can be smoke-tested locally over plain HTTP without standing up real
# TLS certs first — set SECURE_SSL_REDIRECT=False only for that.
SECURE_SSL_REDIRECT = env.bool("SECURE_SSL_REDIRECT", default=True)
# Docker/Kubernetes health probes hit the container directly over plain
# HTTP within the private network/cluster, never through the public
# HTTPS-terminating edge — without this, SECURE_SSL_REDIRECT 301s every
# probe request. `curl -f` (used by docker-compose.prod.yml's healthcheck)
# doesn't treat a 3xx as a failure either, so this silently "passes" a
# healthcheck that never actually reaches the view — caught by live
# verification, not by the test suite.
SECURE_REDIRECT_EXEMPT = [r"^api/v1/health"]
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"

EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"

# ---------------------------------------------------------------------------
# Static files — whitenoise serves collected static assets (admin CSS/JS,
# DRF browsable API, Swagger UI) directly from the Django process. No
# shared volume or S3 needed for an internal ops tool; nginx just
# reverse-proxies everything through.
# ---------------------------------------------------------------------------
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    *MIDDLEWARE[1:],  # noqa: F405 — MIDDLEWARE comes from base.py's star import
]

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

# ---------------------------------------------------------------------------
# Database — a real managed Postgres in production; sslmode is
# configurable since managed providers vary in what they require/support.
# ---------------------------------------------------------------------------
DATABASES["default"]["OPTIONS"] = {"sslmode": env("DB_SSLMODE", default="require")}  # noqa: F405

# ---------------------------------------------------------------------------
# Error tracking — a no-op unless SENTRY_DSN is actually set. Never
# mandatory: this platform runs perfectly well without it.
# ---------------------------------------------------------------------------
SENTRY_DSN = env("SENTRY_DSN", default="")
if SENTRY_DSN:
    import sentry_sdk
    from sentry_sdk.integrations.celery import CeleryIntegration
    from sentry_sdk.integrations.django import DjangoIntegration

    sentry_sdk.init(
        dsn=SENTRY_DSN,
        integrations=[DjangoIntegration(), CeleryIntegration()],
        traces_sample_rate=env.float("SENTRY_TRACES_SAMPLE_RATE", default=0.0),
        send_default_pii=False,
    )

# ---------------------------------------------------------------------------
# Logging — structured JSON to stdout, the correct pattern for
# container/Kubernetes log aggregation (replaces base.py's plain-text
# console formatter, which is fine for local `docker compose logs` but
# doesn't parse well in a log-aggregation pipeline).
# ---------------------------------------------------------------------------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {
            "()": "pythonjsonlogger.jsonlogger.JsonFormatter",
            "format": "%(asctime)s %(levelname)s %(name)s %(message)s",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "json",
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
