import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.accounts.tests.factories import UserFactory
from apps.analytics.models import PredictionType, RFEventType
from apps.analytics.tests.factories import AIPredictionFactory, HealthScoreFactory, RFEventFactory
from apps.devices.tests.factories import DeviceFactory

pytestmark = pytest.mark.django_db


def _authed_client(username, role, password="S3curePassw0rd!"):
    UserFactory(username=username, password=password, role=role)
    client = APIClient()
    tokens = client.post(reverse("token-obtain"), {"username": username, "password": password}, format="json").data
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    return client


def test_any_authenticated_role_can_list_health_scores():
    HealthScoreFactory()
    client = _authed_client("viewer", RoleChoices.READ_ONLY)

    response = client.get(reverse("health-score-list"))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["count"] == 1


def test_predictions_filterable_by_type():
    AIPredictionFactory(prediction_type=PredictionType.CONGESTION)
    AIPredictionFactory(prediction_type=PredictionType.HARDWARE_FAILURE)
    client = _authed_client("noc", RoleChoices.NOC_ENGINEER)

    response = client.get(reverse("ai-prediction-list"), {"prediction_type": PredictionType.CONGESTION})

    assert response.status_code == status.HTTP_200_OK
    assert response.data["count"] == 1
    assert response.data["results"][0]["prediction_type"] == PredictionType.CONGESTION


def test_rf_events_filterable_by_resolved():
    RFEventFactory(event_type=RFEventType.INTERFERENCE)
    RFEventFactory(event_type=RFEventType.HIDDEN_NODE, resolved_at="2026-01-01T00:00:00Z")
    client = _authed_client("rfeng", RoleChoices.RF_ENGINEER)

    response = client.get(reverse("rf-event-list"), {"resolved": "false"})

    assert response.status_code == status.HTTP_200_OK
    assert response.data["count"] == 1
    assert response.data["results"][0]["event_type"] == RFEventType.INTERFERENCE


def test_resolve_requires_rf_engineer_or_above():
    event = RFEventFactory()
    client = _authed_client("noc2", RoleChoices.NOC_ENGINEER)

    response = client.patch(reverse("rf-event-resolve", args=[event.pk]))

    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_rf_engineer_can_resolve_event():
    event = RFEventFactory()
    client = _authed_client("rfeng2", RoleChoices.RF_ENGINEER)

    response = client.patch(reverse("rf-event-resolve", args=[event.pk]))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["is_resolved"] is True


def test_recompute_requires_noc_or_above():
    client = _authed_client("ops", RoleChoices.OPERATIONS)

    response = client.post(reverse("analytics-recompute"))

    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_recompute_enqueues_three_tasks(monkeypatch):
    from apps.analytics import views

    class _FakeAsyncResult:
        id = "fake-id"

    monkeypatch.setattr(views.run_device_analytics_task, "delay", lambda: _FakeAsyncResult())
    monkeypatch.setattr(views.run_congestion_capacity_forecasts_task, "delay", lambda: _FakeAsyncResult())
    monkeypatch.setattr(views.run_customer_experience_scoring_task, "delay", lambda: _FakeAsyncResult())

    client = _authed_client("noc3", RoleChoices.NOC_ENGINEER)
    response = client.post(reverse("analytics-recompute"))

    assert response.status_code == status.HTTP_202_ACCEPTED
    assert response.data["device_analytics_task_id"] == "fake-id"


def test_device_latest_health_score_action():
    device = DeviceFactory()
    HealthScoreFactory(device=device, score=42.0)
    client = _authed_client("exec", RoleChoices.EXECUTIVE)

    response = client.get(reverse("device-latest-health-score", args=[device.pk]))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["score"] == 42.0


def test_device_latest_health_score_404_when_none():
    device = DeviceFactory()
    client = _authed_client("exec2", RoleChoices.EXECUTIVE)

    response = client.get(reverse("device-latest-health-score", args=[device.pk]))

    assert response.status_code == status.HTTP_404_NOT_FOUND
