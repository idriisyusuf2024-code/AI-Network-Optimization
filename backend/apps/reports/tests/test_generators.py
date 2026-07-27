import pytest
from django.utils import timezone

from apps.analytics.models import PredictionType, RFEventType, Severity
from apps.analytics.tests.factories import AIPredictionFactory, HealthScoreFactory, RFEventFactory
from apps.automation.models import JobStatus
from apps.automation.tests.factories import AutomationJobFactory
from apps.devices.tests.factories import DeviceFactory
from apps.optimization.models import RecommendationStatus
from apps.optimization.tests.factories import OptimizationRecommendationFactory
from apps.reports.services import generators
from apps.towers.tests.factories import SectorFactory

pytestmark = pytest.mark.django_db


def _window():
    now = timezone.now()
    return now - timezone.timedelta(days=7), now + timezone.timedelta(seconds=1)


class TestNetworkHealthReport:
    def test_rows_and_summary(self):
        start, end = _window()
        device = DeviceFactory()
        HealthScoreFactory(device=device, score=80.0)
        HealthScoreFactory(device=device, score=90.0)
        RFEventFactory(event_type=RFEventType.INTERFERENCE, severity=Severity.HIGH, device=device)

        report = generators.generate_network_health_report(start, end)

        assert report["summary"]["device_count"] == 1
        assert report["summary"]["average_score_overall"] == pytest.approx(85.0)
        assert report["summary"]["rf_events_by_type"] == {RFEventType.INTERFERENCE: 1}
        assert report["summary"]["rf_events_by_severity"] == {Severity.HIGH: 1}
        assert report["rows"][0]["average_score"] == pytest.approx(85.0)

    def test_excludes_data_outside_window(self):
        start, end = _window()
        out_of_window = timezone.now() - timezone.timedelta(days=30)
        score = HealthScoreFactory(score=50.0)
        score.computed_at = out_of_window
        score.save(update_fields=["computed_at"])

        report = generators.generate_network_health_report(start, end)

        assert report["summary"]["device_count"] == 0


class TestCapacityPlanningReport:
    def test_rows_and_summary(self):
        start, end = _window()
        sector = SectorFactory()
        AIPredictionFactory(
            device=None, sector=sector, prediction_type=PredictionType.CONGESTION, predicted_value=75.0,
            confidence_score=0.8, horizon="24h",
        )

        report = generators.generate_capacity_planning_report(start, end)

        assert report["summary"]["sector_count"] == 1
        assert report["summary"]["average_confidence"] == pytest.approx(0.8)
        assert report["rows"][0]["sector_id"] == sector.pk

    def test_empty_window_produces_no_rows(self):
        start, end = _window()

        report = generators.generate_capacity_planning_report(start, end)

        assert report["rows"] == []
        assert report["summary"]["average_confidence"] is None


class TestOptimizationActivityReport:
    def test_status_and_type_breakdown(self):
        start, end = _window()
        OptimizationRecommendationFactory(status=RecommendationStatus.APPLIED)
        OptimizationRecommendationFactory(status=RecommendationStatus.REJECTED)
        # AutomationJobFactory's default recommendation is itself created in
        # this window (status=APPROVED), so it also counts toward the totals.
        AutomationJobFactory(status=JobStatus.SUCCEEDED)

        report = generators.generate_optimization_activity_report(start, end)

        assert report["summary"]["recommendations_by_status"][RecommendationStatus.APPLIED] == 1
        assert report["summary"]["recommendations_by_status"][RecommendationStatus.REJECTED] == 1
        assert report["summary"]["recommendations_by_status"][RecommendationStatus.APPROVED] == 1
        assert report["summary"]["automation_jobs_by_status"][JobStatus.SUCCEEDED] == 1
        assert report["summary"]["approval_rate"] == pytest.approx(0.5)
        assert len(report["rows"]) == 3


class TestCustomerExperienceReport:
    def test_rows_and_poor_experience_count(self):
        start, end = _window()
        AIPredictionFactory(
            prediction_type=PredictionType.CUSTOMER_EXPERIENCE,
            predicted_value=30.0,
            details={"label": "poor", "subscriber_id": 1, "subscriber_account_number": "ACC-000001"},
        )
        AIPredictionFactory(
            prediction_type=PredictionType.CUSTOMER_EXPERIENCE,
            predicted_value=90.0,
            details={"label": "excellent", "subscriber_id": 2, "subscriber_account_number": "ACC-000002"},
            device=DeviceFactory(mac_address="AA:BB:CC:00:05:00"),
        )

        report = generators.generate_customer_experience_report(start, end)

        assert report["summary"]["subscriber_count"] == 2
        assert report["summary"]["average_score"] == pytest.approx(60.0)
        assert report["summary"]["poor_experience_count"] == 1
