import redis
from django.conf import settings
from django.db import connection
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


class HealthCheckView(APIView):
    """Unauthenticated combined DB+Redis check — kept for manual
    verification and dashboards. For Kubernetes probes, use `LivenessView`
    and `ReadinessView` instead: a livenessProbe that depends on the
    database means a transient DB blip restarts every pod for no reason,
    which this single combined endpoint would cause if used for both.
    """

    permission_classes = [AllowAny]

    def get(self, request):
        checks = {"database": self._check_database(), "redis": self._check_redis()}
        healthy = all(checks.values())
        return Response(
            {"status": "ok" if healthy else "degraded", "checks": checks},
            status=status.HTTP_200_OK if healthy else status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    @staticmethod
    def _check_database() -> bool:
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
            return True
        except Exception:
            return False

    @staticmethod
    def _check_redis() -> bool:
        try:
            client = redis.from_url(settings.REDIS_URL, socket_connect_timeout=2)
            return bool(client.ping())
        except Exception:
            return False


class LivenessView(APIView):
    """K8s livenessProbe target — process-only, no external dependency
    checks. A failure here means "restart this pod," which should never
    be triggered by a transient DB/Redis blip.
    """

    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"status": "ok"})


class ReadinessView(APIView):
    """K8s readinessProbe target — gates whether this pod receives
    traffic. Reuses HealthCheckView's exact DB/Redis checks.
    """

    permission_classes = [AllowAny]

    def get(self, request):
        checks = {
            "database": HealthCheckView._check_database(),
            "redis": HealthCheckView._check_redis(),
        }
        ready = all(checks.values())
        return Response(
            {"status": "ready" if ready else "not_ready", "checks": checks},
            status=status.HTTP_200_OK if ready else status.HTTP_503_SERVICE_UNAVAILABLE,
        )
