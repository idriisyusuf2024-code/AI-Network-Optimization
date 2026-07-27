import pytest

from apps.accounts.models import RoleChoices
from apps.analytics.models import PredictionType, RFEventType, Severity
from apps.analytics.tests.factories import AIPredictionFactory, RFEventFactory
from apps.automation.models import JobStatus
from apps.automation.tests.factories import AutomationJobFactory
from apps.notifications import signals
from apps.notifications.models import NotificationType
from apps.optimization.models import RecommendationStatus
from apps.optimization.tests.factories import OptimizationRecommendationFactory

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _capture_notify_roles(monkeypatch):
    calls = []
    monkeypatch.setattr(signals, "notify_roles", lambda roles, **kwargs: calls.append((roles, kwargs)))
    return calls


def test_rf_event_created_notifies_rf_engineer_and_noc(_capture_notify_roles):
    RFEventFactory(event_type=RFEventType.INTERFERENCE, severity=Severity.HIGH)

    assert len(_capture_notify_roles) == 1
    roles, kwargs = _capture_notify_roles[0]
    assert set(roles) == {RoleChoices.RF_ENGINEER, RoleChoices.NOC_ENGINEER}
    assert kwargs["notification_type"] == NotificationType.RF_EVENT


def test_low_risk_hardware_prediction_does_not_notify(_capture_notify_roles):
    AIPredictionFactory(prediction_type=PredictionType.HARDWARE_FAILURE, details={"risk_level": "low"})

    assert _capture_notify_roles == []


def test_critical_risk_hardware_prediction_notifies(_capture_notify_roles):
    AIPredictionFactory(prediction_type=PredictionType.HARDWARE_FAILURE, details={"risk_level": "critical"})

    assert len(_capture_notify_roles) == 1
    _roles, kwargs = _capture_notify_roles[0]
    assert kwargs["notification_type"] == NotificationType.HARDWARE_RISK


def test_non_hardware_prediction_does_not_notify(_capture_notify_roles):
    AIPredictionFactory(prediction_type=PredictionType.CONGESTION)

    assert _capture_notify_roles == []


def test_pending_recommendation_notifies_rf_engineer(_capture_notify_roles):
    OptimizationRecommendationFactory(status=RecommendationStatus.PENDING)

    recommendation_calls = [c for c in _capture_notify_roles if c[1]["notification_type"] == NotificationType.RECOMMENDATION_PENDING]
    assert len(recommendation_calls) == 1
    roles, _kwargs = recommendation_calls[0]
    assert roles == [RoleChoices.RF_ENGINEER]


def test_approved_recommendation_does_not_notify(_capture_notify_roles):
    OptimizationRecommendationFactory(status=RecommendationStatus.APPROVED)

    recommendation_calls = [c for c in _capture_notify_roles if c[1]["notification_type"] == NotificationType.RECOMMENDATION_PENDING]
    assert recommendation_calls == []


def test_new_job_pending_approval_notifies_rf_engineer(_capture_notify_roles):
    # AutomationJobFactory's default recommendation is itself pending->approved,
    # which also fires a recommendation notification; filter to the job one.
    AutomationJobFactory(status=JobStatus.PENDING_APPROVAL)

    job_calls = [c for c in _capture_notify_roles if c[1]["notification_type"] == NotificationType.JOB_PENDING_APPROVAL]
    assert len(job_calls) == 1
    roles, _kwargs = job_calls[0]
    assert roles == [RoleChoices.RF_ENGINEER]


def test_job_transitioning_to_failed_notifies_rf_engineer_and_noc(_capture_notify_roles):
    job = AutomationJobFactory(status=JobStatus.APPROVED)
    _capture_notify_roles.clear()

    job.status = JobStatus.FAILED
    job.save(update_fields=["status"])

    job_calls = [c for c in _capture_notify_roles if c[1]["notification_type"] == NotificationType.JOB_FAILED]
    assert len(job_calls) == 1
    roles, _kwargs = job_calls[0]
    assert set(roles) == {RoleChoices.RF_ENGINEER, RoleChoices.NOC_ENGINEER}


def test_job_created_directly_as_failed_does_not_notify_job_failed(_capture_notify_roles):
    # Real jobs always start pending_approval/approved and transition later;
    # a job created directly as failed shouldn't retroactively fire the
    # "transitioned to failed" notification.
    AutomationJobFactory(status=JobStatus.FAILED)

    job_calls = [c for c in _capture_notify_roles if c[1]["notification_type"] == NotificationType.JOB_FAILED]
    assert job_calls == []
