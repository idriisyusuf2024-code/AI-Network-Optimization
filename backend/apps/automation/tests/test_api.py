import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.accounts.tests.factories import UserFactory
from apps.automation.models import ExecutionMode, JobStatus
from apps.automation.tests.factories import ApprovedRecommendationFactory, AutomationJobFactory
from apps.optimization.models import RecommendationStatus
from apps.optimization.tests.factories import OptimizationRecommendationFactory

pytestmark = pytest.mark.django_db


def _authed_client(username, role, password="S3curePassw0rd!"):
    UserFactory(username=username, password=password, role=role)
    client = APIClient()
    tokens = client.post(reverse("token-obtain"), {"username": username, "password": password}, format="json").data
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    return client


def test_any_authenticated_role_can_list_jobs():
    AutomationJobFactory()
    client = _authed_client("viewer", RoleChoices.READ_ONLY)

    response = client.get(reverse("automation-job-list"))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["count"] == 1


def test_create_job_requires_rf_engineer_or_above():
    recommendation = ApprovedRecommendationFactory()
    client = _authed_client("noc", RoleChoices.NOC_ENGINEER)

    response = client.post(
        reverse("automation-job-create-job"), {"recommendation": recommendation.pk}, format="json"
    )

    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_rf_engineer_can_create_job():
    recommendation = ApprovedRecommendationFactory()
    client = _authed_client("rfeng", RoleChoices.RF_ENGINEER)

    response = client.post(
        reverse("automation-job-create-job"),
        {"recommendation": recommendation.pk, "execution_mode": ExecutionMode.MANUAL, "dry_run": True},
        format="json",
    )

    assert response.status_code == status.HTTP_201_CREATED
    assert response.data["status"] == JobStatus.PENDING_APPROVAL


def test_create_job_rejects_non_approved_recommendation():
    recommendation = OptimizationRecommendationFactory(status=RecommendationStatus.PENDING)
    client = _authed_client("rfeng2", RoleChoices.RF_ENGINEER)

    response = client.post(
        reverse("automation-job-create-job"), {"recommendation": recommendation.pk}, format="json"
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST


def test_approve_requires_rf_engineer_or_above():
    job = AutomationJobFactory()
    client = _authed_client("noc2", RoleChoices.NOC_ENGINEER)

    response = client.patch(reverse("automation-job-approve", args=[job.pk]))

    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_rf_engineer_can_approve_job():
    job = AutomationJobFactory()
    client = _authed_client("rfeng3", RoleChoices.RF_ENGINEER)

    response = client.patch(reverse("automation-job-approve", args=[job.pk]))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["status"] == JobStatus.APPROVED


def test_execute_requires_rf_engineer_or_above():
    job = AutomationJobFactory(status=JobStatus.APPROVED)
    client = _authed_client("noc3", RoleChoices.NOC_ENGINEER)

    response = client.post(reverse("automation-job-execute", args=[job.pk]))

    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_execute_dry_run_job_via_api():
    recommendation = ApprovedRecommendationFactory(recommended_values={"tx_power_dbm": 28})
    recommendation.simulation.baseline_snapshot = {
        "center_frequency_mhz": recommendation.sector.center_frequency_mhz,
        "channel_width_mhz": recommendation.sector.channel_width_mhz,
        "tx_power_dbm": recommendation.sector.tx_power_dbm,
        "antenna_gain_dbi": recommendation.sector.antenna_gain_dbi,
        "frequency_band": recommendation.sector.frequency_band,
    }
    recommendation.simulation.save(update_fields=["baseline_snapshot"])
    job = AutomationJobFactory(recommendation=recommendation, status=JobStatus.APPROVED, dry_run=True)
    client = _authed_client("rfeng4", RoleChoices.RF_ENGINEER)

    response = client.post(reverse("automation-job-execute", args=[job.pk]))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["status"] == JobStatus.SUCCEEDED
    assert response.data["result"]["dry_run"] is True


def test_execute_rejects_wrong_status():
    job = AutomationJobFactory(status=JobStatus.PENDING_APPROVAL)
    client = _authed_client("rfeng5", RoleChoices.RF_ENGINEER)

    response = client.post(reverse("automation-job-execute", args=[job.pk]))

    assert response.status_code == status.HTTP_400_BAD_REQUEST


def test_rollback_requires_rf_engineer_or_above():
    job = AutomationJobFactory(status=JobStatus.SUCCEEDED)
    client = _authed_client("noc4", RoleChoices.NOC_ENGINEER)

    response = client.post(reverse("automation-job-rollback", args=[job.pk]))

    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_rollback_rejects_wrong_status():
    job = AutomationJobFactory(status=JobStatus.PENDING_APPROVAL)
    client = _authed_client("rfeng6", RoleChoices.RF_ENGINEER)

    response = client.post(reverse("automation-job-rollback", args=[job.pk]))

    assert response.status_code == status.HTTP_400_BAD_REQUEST


def test_filter_jobs_by_status():
    AutomationJobFactory(status=JobStatus.SUCCEEDED)
    AutomationJobFactory(status=JobStatus.PENDING_APPROVAL)
    client = _authed_client("rfeng7", RoleChoices.RF_ENGINEER)

    response = client.get(reverse("automation-job-list"), {"status": JobStatus.SUCCEEDED})

    assert response.status_code == status.HTTP_200_OK
    assert response.data["count"] == 1
    assert response.data["results"][0]["status"] == JobStatus.SUCCEEDED
