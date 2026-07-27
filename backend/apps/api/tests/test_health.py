import pytest
from django.urls import reverse
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


def test_health_check_reports_database_status():
    client = APIClient()

    response = client.get(reverse("health-check"))

    assert response.status_code in (200, 503)
    assert "database" in response.data["checks"]
    assert "redis" in response.data["checks"]
    assert response.data["checks"]["database"] is True


def test_health_check_requires_no_authentication():
    client = APIClient()

    response = client.get(reverse("health-check"))

    assert response.status_code != 401


def test_liveness_never_checks_dependencies():
    client = APIClient()

    response = client.get(reverse("health-live"))

    assert response.status_code == 200
    assert response.data == {"status": "ok"}


def test_readiness_reports_database_and_redis_status():
    client = APIClient()

    response = client.get(reverse("health-ready"))

    assert response.status_code in (200, 503)
    assert "database" in response.data["checks"]
    assert "redis" in response.data["checks"]
    assert response.data["checks"]["database"] is True


def test_readiness_reports_503_when_redis_unreachable(monkeypatch):
    from apps.api.views import HealthCheckView

    monkeypatch.setattr(HealthCheckView, "_check_redis", staticmethod(lambda: False))
    client = APIClient()

    response = client.get(reverse("health-ready"))

    assert response.status_code == 503
    assert response.data["status"] == "not_ready"
