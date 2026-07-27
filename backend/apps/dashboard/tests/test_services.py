import pytest
from django.utils import timezone

from apps.analytics.models import PredictionType, RFEventType, Severity
from apps.analytics.tests.factories import AIPredictionFactory, HealthScoreFactory, RFEventFactory
from apps.automation.models import JobStatus
from apps.automation.tests.factories import AutomationJobFactory
from apps.customers.tests.factories import SubscriberFactory
from apps.dashboard import services
from apps.devices.models import DeviceStatus
from apps.devices.tests.factories import DeviceFactory
from apps.optimization.models import RecommendationStatus
from apps.optimization.tests.factories import OptimizationRecommendationFactory
from apps.telemetry.tests.factories import TelemetryReadingFactory
from apps.towers.tests.factories import SectorFactory, TowerSiteFactory

pytestmark = pytest.mark.django_db


class TestNetworkOverview:
    def test_counts_by_status(self):
        DeviceFactory(status=DeviceStatus.ONLINE)
        DeviceFactory(status=DeviceStatus.ONLINE, mac_address="AA:BB:CC:00:01:00")
        DeviceFactory(status=DeviceStatus.OFFLINE, mac_address="AA:BB:CC:00:01:01")

        overview = services.network_overview()

        assert overview["devices_by_status"][DeviceStatus.ONLINE] == 2
        assert overview["devices_by_status"][DeviceStatus.OFFLINE] == 1

    def test_average_health_score(self):
        HealthScoreFactory(score=80.0)
        HealthScoreFactory(score=90.0, device=DeviceFactory(mac_address="AA:BB:CC:00:02:00"))

        overview = services.network_overview()

        assert overview["average_health_score"] == pytest.approx(85.0)

    def test_unresolved_rf_events_by_severity(self):
        RFEventFactory(severity=Severity.HIGH)
        RFEventFactory(severity=Severity.HIGH, device=DeviceFactory(mac_address="AA:BB:CC:00:03:00"))
        resolved = RFEventFactory(severity=Severity.CRITICAL, device=DeviceFactory(mac_address="AA:BB:CC:00:03:01"))
        resolved.resolved_at = timezone.now()
        resolved.save(update_fields=["resolved_at"])

        overview = services.network_overview()

        assert overview["unresolved_rf_events_by_severity"] == {Severity.HIGH: 2}

    def test_pending_and_failed_counts(self):
        OptimizationRecommendationFactory(status=RecommendationStatus.PENDING)
        AutomationJobFactory(status=JobStatus.PENDING_APPROVAL)
        AutomationJobFactory(status=JobStatus.FAILED)

        overview = services.network_overview()

        assert overview["pending_recommendations_count"] == 1
        assert overview["pending_automation_jobs_count"] == 1
        assert overview["failed_automation_jobs_count"] == 1


class TestExecutiveSummary:
    def test_total_subscribers_and_scores(self):
        SubscriberFactory()
        SubscriberFactory(account_number="ACC-999999")
        AIPredictionFactory(prediction_type=PredictionType.CUSTOMER_EXPERIENCE, predicted_value=70.0)

        summary = services.executive_summary()

        assert summary["total_subscribers"] == 2
        assert summary["average_customer_experience_score"] == pytest.approx(70.0)

    def test_approval_rate(self):
        OptimizationRecommendationFactory(status=RecommendationStatus.APPLIED)
        OptimizationRecommendationFactory(status=RecommendationStatus.APPLIED)
        OptimizationRecommendationFactory(status=RecommendationStatus.REJECTED)

        summary = services.executive_summary()

        assert summary["recommendation_approval_rate_30d"] == pytest.approx(2 / 3, rel=1e-3)

    def test_approval_rate_none_when_nothing_decided(self):
        OptimizationRecommendationFactory(status=RecommendationStatus.PENDING)

        summary = services.executive_summary()

        assert summary["recommendation_approval_rate_30d"] is None

    def test_top_risk_sectors_ranked_by_open_event_count(self):
        tower = TowerSiteFactory()
        quiet_sector = SectorFactory(tower_site=tower)
        noisy_sector = SectorFactory(tower_site=tower, name="Noisy Sector")
        RFEventFactory(sector=quiet_sector, device=None)
        RFEventFactory(sector=noisy_sector, device=None)
        RFEventFactory(sector=noisy_sector, device=None, event_type=RFEventType.ANOMALY)

        summary = services.executive_summary()

        assert summary["top_risk_sectors"][0]["sector_id"] == noisy_sector.pk
        assert summary["top_risk_sectors"][0]["open_event_count"] == 2


class TestNocAlerts:
    def test_unresolved_rf_events_listed(self):
        RFEventFactory()

        alerts = services.noc_alerts()

        assert len(alerts["unresolved_rf_events"]) == 1

    def test_high_risk_devices_filtered_by_risk_level(self):
        low_risk_device = DeviceFactory()
        high_risk_device = DeviceFactory(mac_address="AA:BB:CC:00:04:00")
        AIPredictionFactory(
            device=low_risk_device,
            prediction_type=PredictionType.HARDWARE_FAILURE,
            details={"risk_level": "low"},
        )
        AIPredictionFactory(
            device=high_risk_device,
            prediction_type=PredictionType.HARDWARE_FAILURE,
            details={"risk_level": "critical"},
        )

        alerts = services.noc_alerts()

        device_ids = {d["device_id"] for d in alerts["high_risk_devices"]}
        assert device_ids == {high_risk_device.pk}

    def test_failed_jobs_and_pending_recommendations_listed(self):
        AutomationJobFactory(status=JobStatus.FAILED)
        OptimizationRecommendationFactory(status=RecommendationStatus.PENDING)

        alerts = services.noc_alerts()

        assert len(alerts["failed_automation_jobs"]) == 1
        assert len(alerts["pending_recommendations"]) == 1


class TestGatherAnalysisContext:
    def test_worst_health_scores_sorted_ascending_with_device_name(self):
        healthy = DeviceFactory(name="Healthy-Device")
        unhealthy = DeviceFactory(name="Unhealthy-Device", mac_address="AA:BB:CC:00:05:00")
        HealthScoreFactory(device=healthy, score=90.0, factors={"rssi": 95.0})
        HealthScoreFactory(device=unhealthy, score=30.0, factors={"rssi": 10.0})

        context = services.gather_analysis_context()

        assert [row["device_name"] for row in context["worst_health_scores"]] == ["Unhealthy-Device", "Healthy-Device"]
        assert context["worst_health_scores"][0]["score"] == pytest.approx(30.0)
        assert context["worst_health_scores"][0]["factors"] == {"rssi": 10.0}

    def test_worst_health_scores_capped_at_limit(self):
        for i in range(3):
            HealthScoreFactory(device=DeviceFactory(mac_address=f"AA:BB:CC:00:06:0{i}"), score=50.0)

        context = services.gather_analysis_context(limit_devices=2)

        assert len(context["worst_health_scores"]) == 2

    def test_includes_noc_alerts_data_too(self):
        RFEventFactory()

        context = services.gather_analysis_context()

        assert len(context["unresolved_rf_events"]) == 1
        assert "worst_health_scores" in context

    def test_device_throughput_includes_devices_with_real_data(self):
        device = DeviceFactory(name="Busy-Device")
        TelemetryReadingFactory(device=device, throughput_rx_mbps=12.5, throughput_tx_mbps=45.0, connected_clients=20)

        context = services.gather_analysis_context()

        assert context["device_throughput"] == [
            {
                "device_id": device.id,
                "device_name": "Busy-Device",
                "upload_mbps": 12.5,
                "download_mbps": 45.0,
                "connected_clients": 20,
            }
        ]

    def test_device_throughput_excludes_devices_with_no_throughput_data(self):
        device = DeviceFactory(name="No-Throughput-Device")
        TelemetryReadingFactory(device=device, throughput_rx_mbps=None, throughput_tx_mbps=None)

        context = services.gather_analysis_context()

        assert context["device_throughput"] == []
