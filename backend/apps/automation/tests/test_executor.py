import pytest
from django.utils import timezone

from apps.automation.models import AutomationJob, ExecutionMode, JobStatus
from apps.automation.services import device_push, executor
from apps.automation.services.device_push import DevicePushError
from apps.automation.services.executor import ExecutionSafetyError
from apps.automation.tests.factories import ApprovedRecommendationFactory, AutomationJobFactory
from apps.devices.models import DeviceRole
from apps.devices.tests.factories import DeviceFactory
from apps.optimization.models import RecommendationStatus, RiskLevel
from apps.optimization.tests.factories import OptimizationRecommendationFactory, RFSimulationFactory

pytestmark = pytest.mark.django_db


def _baseline_matching_sector(sector):
    return {
        "center_frequency_mhz": sector.center_frequency_mhz,
        "channel_width_mhz": sector.channel_width_mhz,
        "tx_power_dbm": sector.tx_power_dbm,
        "antenna_gain_dbi": sector.antenna_gain_dbi,
        "frequency_band": sector.frequency_band,
    }


def _approved_recommendation_with_matching_baseline(**kwargs):
    recommendation = ApprovedRecommendationFactory(**kwargs)
    recommendation.simulation.baseline_snapshot = _baseline_matching_sector(recommendation.sector)
    recommendation.simulation.save(update_fields=["baseline_snapshot"])
    return recommendation


class TestCreateJobForRecommendation:
    def test_rejects_non_approved_recommendation(self):
        recommendation = OptimizationRecommendationFactory(status=RecommendationStatus.PENDING)
        with pytest.raises(ExecutionSafetyError):
            executor.create_job_for_recommendation(recommendation, ExecutionMode.MANUAL)

    def test_manual_mode_stays_pending_approval(self):
        recommendation = ApprovedRecommendationFactory()
        job = executor.create_job_for_recommendation(recommendation, ExecutionMode.MANUAL)
        assert job.status == JobStatus.PENDING_APPROVAL
        assert job.approved_by is None

    def test_automatic_mode_rejected_when_disabled(self, settings):
        settings.AUTOMATION_ALLOW_AUTOMATIC_EXECUTION = False
        recommendation = ApprovedRecommendationFactory(confidence_score=0.95, risk_level=RiskLevel.LOW)
        with pytest.raises(ExecutionSafetyError):
            executor.create_job_for_recommendation(recommendation, ExecutionMode.AUTOMATIC)

    def test_automatic_mode_rejected_below_confidence_bar(self, settings):
        settings.AUTOMATION_ALLOW_AUTOMATIC_EXECUTION = True
        settings.AUTOMATION_AUTOMATIC_MIN_CONFIDENCE = 0.85
        recommendation = ApprovedRecommendationFactory(confidence_score=0.5, risk_level=RiskLevel.LOW)
        with pytest.raises(ExecutionSafetyError):
            executor.create_job_for_recommendation(recommendation, ExecutionMode.AUTOMATIC)

    def test_automatic_mode_rejected_above_risk_ceiling(self, settings):
        settings.AUTOMATION_ALLOW_AUTOMATIC_EXECUTION = True
        settings.AUTOMATION_AUTOMATIC_MAX_RISK_LEVEL = RiskLevel.LOW
        recommendation = ApprovedRecommendationFactory(confidence_score=0.95, risk_level=RiskLevel.HIGH)
        with pytest.raises(ExecutionSafetyError):
            executor.create_job_for_recommendation(recommendation, ExecutionMode.AUTOMATIC)

    def test_automatic_mode_auto_approves_when_bar_cleared(self, settings):
        settings.AUTOMATION_ALLOW_AUTOMATIC_EXECUTION = True
        settings.AUTOMATION_AUTOMATIC_MIN_CONFIDENCE = 0.85
        settings.AUTOMATION_AUTOMATIC_MAX_RISK_LEVEL = RiskLevel.MEDIUM
        recommendation = ApprovedRecommendationFactory(confidence_score=0.95, risk_level=RiskLevel.LOW)

        job = executor.create_job_for_recommendation(recommendation, ExecutionMode.AUTOMATIC)

        assert job.status == JobStatus.APPROVED
        assert job.approved_by is None
        assert job.approved_at is not None


class TestApproveJob:
    def test_rejects_non_pending_status(self):
        job = AutomationJobFactory(status=JobStatus.APPROVED)
        with pytest.raises(ExecutionSafetyError):
            executor.approve_job(job, user=None)

    def test_manual_mode_goes_to_approved(self, django_user_model):
        user = django_user_model.objects.create_user(username="approver", password="x")
        job = AutomationJobFactory(execution_mode=ExecutionMode.MANUAL)

        job = executor.approve_job(job, user)

        assert job.status == JobStatus.APPROVED
        assert job.approved_by == user

    def test_scheduled_mode_goes_to_scheduled(self, django_user_model):
        user = django_user_model.objects.create_user(username="approver2", password="x")
        job = AutomationJobFactory(execution_mode=ExecutionMode.SCHEDULED)

        job = executor.approve_job(job, user)

        assert job.status == JobStatus.SCHEDULED


class TestExecuteJob:
    def test_rejects_wrong_status(self):
        job = AutomationJobFactory(status=JobStatus.PENDING_APPROVAL)
        with pytest.raises(ExecutionSafetyError):
            executor.execute_job(job)

    def test_rejects_future_scheduled_job(self):
        recommendation = _approved_recommendation_with_matching_baseline()
        job = AutomationJobFactory(
            recommendation=recommendation,
            execution_mode=ExecutionMode.SCHEDULED,
            status=JobStatus.SCHEDULED,
            scheduled_for=timezone.now() + timezone.timedelta(hours=1),
        )
        with pytest.raises(ExecutionSafetyError):
            executor.execute_job(job)

    def test_rejects_drifted_sector_config(self):
        recommendation = ApprovedRecommendationFactory()
        recommendation.simulation.baseline_snapshot = {"tx_power_dbm": -999}
        recommendation.simulation.save(update_fields=["baseline_snapshot"])
        job = AutomationJobFactory(recommendation=recommendation, status=JobStatus.APPROVED)

        with pytest.raises(ExecutionSafetyError):
            executor.execute_job(job)

        job.refresh_from_db()
        assert job.status == JobStatus.APPROVED

    def test_dry_run_never_touches_devices(self, monkeypatch):
        recommendation = _approved_recommendation_with_matching_baseline(
            recommended_values={"tx_power_dbm": 28}
        )
        job = AutomationJobFactory(recommendation=recommendation, status=JobStatus.APPROVED, dry_run=True)

        def _boom(*args, **kwargs):
            raise AssertionError("push_config should never be called during a dry run")

        monkeypatch.setattr(device_push, "push_config", _boom)

        job = executor.execute_job(job)

        assert job.status == JobStatus.SUCCEEDED
        assert job.result["dry_run"] is True
        assert job.result["planned_commands"] == ["mca-config set radio1.power 28", "mca-config apply"]
        recommendation.refresh_from_db()
        assert recommendation.status == RecommendationStatus.APPLIED

    def test_real_execution_success_marks_applied(self, monkeypatch):
        recommendation = _approved_recommendation_with_matching_baseline(
            recommended_values={"tx_power_dbm": 28}
        )
        device = DeviceFactory(sector=recommendation.sector, role=DeviceRole.ACCESS_POINT)
        job = AutomationJobFactory(recommendation=recommendation, status=JobStatus.APPROVED, dry_run=False)

        monkeypatch.setattr(
            device_push, "push_config", lambda dev, values, **kw: {"commands_sent": [], "device_outputs": []}
        )
        monkeypatch.setattr(device_push, "read_current_radio_status", lambda dev, **kw: {"wlan.power": "28"})

        job = executor.execute_job(job)

        assert job.status == JobStatus.SUCCEEDED
        assert job.result["devices"][0]["device_id"] == device.pk
        recommendation.refresh_from_db()
        assert recommendation.status == RecommendationStatus.APPLIED

    def test_real_execution_no_devices_fails(self):
        recommendation = _approved_recommendation_with_matching_baseline()
        job = AutomationJobFactory(recommendation=recommendation, status=JobStatus.APPROVED, dry_run=False)

        job = executor.execute_job(job)

        assert job.status == JobStatus.FAILED
        assert "error" in job.result

    def test_real_execution_failure_triggers_auto_rollback_attempt(self, monkeypatch):
        recommendation = _approved_recommendation_with_matching_baseline(
            recommended_values={"tx_power_dbm": 28}, current_values={"tx_power_dbm": 20}
        )
        DeviceFactory(sector=recommendation.sector, role=DeviceRole.ACCESS_POINT)
        job = AutomationJobFactory(recommendation=recommendation, status=JobStatus.APPROVED, dry_run=False)

        def _fail_push(dev, values, **kw):
            raise DevicePushError("push failed")

        monkeypatch.setattr(device_push, "push_config", _fail_push)

        job = executor.execute_job(job)

        assert job.status == JobStatus.FAILED
        assert job.result["devices"][0]["error"] == "push failed"
        recommendation.refresh_from_db()
        assert recommendation.status != RecommendationStatus.APPLIED


class TestRollbackJob:
    def test_rejects_wrong_status(self):
        job = AutomationJobFactory(status=JobStatus.PENDING_APPROVAL)
        with pytest.raises(ExecutionSafetyError):
            executor.rollback_job(job)

    def test_rejects_rolling_back_a_rollback(self):
        original = AutomationJobFactory(status=JobStatus.SUCCEEDED)
        rollback = AutomationJobFactory(status=JobStatus.SUCCEEDED, rollback_of=original)
        with pytest.raises(ExecutionSafetyError):
            executor.rollback_job(rollback)

    def test_rollback_restores_current_values_and_updates_statuses(self, monkeypatch):
        recommendation = _approved_recommendation_with_matching_baseline(
            recommended_values={"channel_width_mhz": 40}, current_values={"channel_width_mhz": 20}
        )
        DeviceFactory(sector=recommendation.sector, role=DeviceRole.ACCESS_POINT)
        original_job = AutomationJobFactory(recommendation=recommendation, status=JobStatus.APPROVED, dry_run=False)

        monkeypatch.setattr(
            device_push, "push_config", lambda dev, values, **kw: {"commands_sent": [], "device_outputs": []}
        )
        monkeypatch.setattr(device_push, "read_current_radio_status", lambda dev, **kw: {})

        original_job = executor.execute_job(original_job)
        assert original_job.status == JobStatus.SUCCEEDED

        rollback = executor.rollback_job(original_job, reason="reverting bad change")

        assert rollback.status == JobStatus.SUCCEEDED
        assert rollback.rollback_of_id == original_job.pk
        original_job.refresh_from_db()
        assert original_job.status == JobStatus.ROLLED_BACK
        recommendation.refresh_from_db()
        assert recommendation.status == RecommendationStatus.ROLLED_BACK


class TestExecuteDueScheduledJobs:
    def test_only_executes_due_jobs(self, monkeypatch):
        recommendation = _approved_recommendation_with_matching_baseline()
        due_job = AutomationJobFactory(
            recommendation=recommendation,
            execution_mode=ExecutionMode.SCHEDULED,
            status=JobStatus.SCHEDULED,
            scheduled_for=timezone.now() - timezone.timedelta(minutes=5),
            dry_run=True,
        )
        future_recommendation = _approved_recommendation_with_matching_baseline()
        future_job = AutomationJobFactory(
            recommendation=future_recommendation,
            execution_mode=ExecutionMode.SCHEDULED,
            status=JobStatus.SCHEDULED,
            scheduled_for=timezone.now() + timezone.timedelta(hours=1),
            dry_run=True,
        )

        result = executor.execute_due_scheduled_jobs()

        assert result["executed"] == 1
        assert result["errors"] == 0
        due_job.refresh_from_db()
        future_job.refresh_from_db()
        assert due_job.status == JobStatus.SUCCEEDED
        assert future_job.status == JobStatus.SCHEDULED
