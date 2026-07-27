import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.accounts.tests.factories import UserFactory
from apps.optimization.models import RecommendationStatus, RecommendationType
from apps.optimization.tests.factories import OptimizationRecommendationFactory
from apps.towers.tests.factories import SectorFactory

pytestmark = pytest.mark.django_db


def _authed_client(username, role, password="S3curePassw0rd!"):
    UserFactory(username=username, password=password, role=role)
    client = APIClient()
    tokens = client.post(reverse("token-obtain"), {"username": username, "password": password}, format="json").data
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    return client


def test_any_authenticated_role_can_list_recommendations():
    OptimizationRecommendationFactory()
    client = _authed_client("viewer", RoleChoices.READ_ONLY)

    response = client.get(reverse("optimization-recommendation-list"))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["count"] == 1


def test_filter_by_recommendation_type():
    OptimizationRecommendationFactory(recommendation_type=RecommendationType.TX_POWER)
    OptimizationRecommendationFactory(recommendation_type=RecommendationType.CHANNEL_WIDTH)
    client = _authed_client("noc", RoleChoices.NOC_ENGINEER)

    response = client.get(reverse("optimization-recommendation-list"), {"recommendation_type": "channel_width"})

    assert response.status_code == status.HTTP_200_OK
    assert response.data["count"] == 1
    assert response.data["results"][0]["recommendation_type"] == "channel_width"


def test_approve_requires_rf_engineer_or_above():
    recommendation = OptimizationRecommendationFactory()
    client = _authed_client("noc2", RoleChoices.NOC_ENGINEER)

    response = client.patch(reverse("optimization-recommendation-approve", args=[recommendation.pk]))

    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_rf_engineer_can_approve():
    recommendation = OptimizationRecommendationFactory()
    client = _authed_client("rfeng", RoleChoices.RF_ENGINEER)

    response = client.patch(reverse("optimization-recommendation-approve", args=[recommendation.pk]))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["status"] == RecommendationStatus.APPROVED
    recommendation.refresh_from_db()
    assert recommendation.reviewed_by is not None


def test_cannot_approve_a_non_pending_recommendation():
    recommendation = OptimizationRecommendationFactory(status=RecommendationStatus.APPROVED)
    client = _authed_client("rfeng2", RoleChoices.RF_ENGINEER)

    response = client.patch(reverse("optimization-recommendation-approve", args=[recommendation.pk]))

    assert response.status_code == status.HTTP_400_BAD_REQUEST


def test_reject_sets_status():
    recommendation = OptimizationRecommendationFactory()
    client = _authed_client("rfeng3", RoleChoices.RF_ENGINEER)

    response = client.patch(reverse("optimization-recommendation-reject", args=[recommendation.pk]))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["status"] == RecommendationStatus.REJECTED


def test_generate_requires_noc_or_above():
    client = _authed_client("ops", RoleChoices.OPERATIONS)

    response = client.post(reverse("optimization-generate"))

    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_generate_enqueues_task(monkeypatch):
    from apps.optimization import views

    class _FakeAsyncResult:
        id = "fake-id"

    monkeypatch.setattr(views.generate_recommendations_task, "delay", lambda: _FakeAsyncResult())

    client = _authed_client("noc3", RoleChoices.NOC_ENGINEER)
    response = client.post(reverse("optimization-generate"))

    assert response.status_code == status.HTTP_202_ACCEPTED
    assert response.data["task_id"] == "fake-id"


def test_simulate_requires_rf_engineer_or_above():
    sector = SectorFactory()
    client = _authed_client("noc4", RoleChoices.NOC_ENGINEER)

    response = client.post(
        reverse("optimization-simulate"), {"sector": sector.pk, "simulation_type": "coverage"}, format="json"
    )

    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_simulate_power_change():
    sector = SectorFactory(tx_power_dbm=20)
    client = _authed_client("rfeng4", RoleChoices.RF_ENGINEER)

    response = client.post(
        reverse("optimization-simulate"),
        {"sector": sector.pk, "simulation_type": "power_change", "tx_power_dbm": 28},
        format="json",
    )

    assert response.status_code == status.HTTP_201_CREATED
    assert (
        response.data["simulated_results"]["candidate_coverage_radius_km"]
        > response.data["simulated_results"]["baseline_coverage_radius_km"]
    )


def test_simulate_rejects_unconfigured_sector():
    sector = SectorFactory(tx_power_dbm=None)
    client = _authed_client("rfeng5", RoleChoices.RF_ENGINEER)

    response = client.post(
        reverse("optimization-simulate"), {"sector": sector.pk, "simulation_type": "coverage"}, format="json"
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST
