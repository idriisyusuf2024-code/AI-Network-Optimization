import pytest
from django.contrib.gis.geos import Point
from django.utils import timezone

from apps.analytics.models import RFEvent, RFEventType
from apps.analytics.tests.factories import HealthScoreFactory
from apps.customers.tests.factories import SubscriberFactory
from apps.devices.tests.factories import DeviceFactory
from apps.optimization.models import OptimizationRecommendation, RecommendationType
from apps.optimization.services import recommendations
from apps.telemetry.tests.factories import TelemetryReadingFactory
from apps.towers.tests.factories import SectorFactory, TowerSiteFactory

pytestmark = pytest.mark.django_db


def _seed_rising_utilization(sector, days=15, per_day_increase=5):
    device = DeviceFactory(sector=sector)
    base = timezone.now() - timezone.timedelta(days=days)
    for i in range(days):
        TelemetryReadingFactory(
            device=device,
            collected_at=base + timezone.timedelta(days=i),
            connected_clients=10 + i * per_day_increase,
            throughput_tx_mbps=5,
            throughput_rx_mbps=5,
        )
    return device


class TestChannelSelection:
    def test_no_recommendation_without_overlapping_neighbor(self):
        sector = SectorFactory()
        assert recommendations.generate_channel_selection_recommendation(sector) is None

    def test_recommends_channel_change_when_overlapping(self):
        tower = TowerSiteFactory()
        sector = SectorFactory(tower_site=tower, center_frequency_mhz=5500, channel_width_mhz=20)
        SectorFactory(tower_site=tower, center_frequency_mhz=5505, channel_width_mhz=20)

        result = recommendations.generate_channel_selection_recommendation(sector)

        assert result is not None
        assert result.recommendation_type == RecommendationType.CHANNEL_SELECTION
        assert result.simulation is not None
        assert OptimizationRecommendation.objects.filter(pk=result.pk).exists()


class TestTxPower:
    def test_no_recommendation_without_health_scores(self):
        sector = SectorFactory()
        DeviceFactory(sector=sector)
        assert recommendations.generate_tx_power_recommendation(sector) is None

    def test_no_recommendation_when_rssi_healthy(self):
        sector = SectorFactory()
        device = DeviceFactory(sector=sector)
        HealthScoreFactory(device=device, factors={"rssi": 90})
        assert recommendations.generate_tx_power_recommendation(sector) is None

    def test_recommends_power_increase_when_rssi_poor(self):
        sector = SectorFactory(tx_power_dbm=20)
        device = DeviceFactory(sector=sector)
        HealthScoreFactory(device=device, factors={"rssi": 20})

        result = recommendations.generate_tx_power_recommendation(sector)

        assert result is not None
        assert result.recommended_values["tx_power_dbm"] > 20
        assert result.expected_improvement["average_rssi_improvement_db"] > 0


class TestChannelWidth:
    def test_no_recommendation_without_signal(self):
        sector = SectorFactory()
        assert recommendations.generate_channel_width_recommendation(sector) is None

    def test_narrows_when_active_interference(self):
        sector = SectorFactory(channel_width_mhz=20)
        RFEvent.objects.create(sector=sector, event_type=RFEventType.INTERFERENCE, confidence=0.9)

        result = recommendations.generate_channel_width_recommendation(sector)

        assert result is not None
        assert result.recommended_values["channel_width_mhz"] < 20
        assert result.risk_factors["is_reactive"] is True

    def test_widens_when_congestion_rising_and_no_interference(self):
        sector = SectorFactory(channel_width_mhz=20)
        _seed_rising_utilization(sector)

        result = recommendations.generate_channel_width_recommendation(sector)

        assert result is not None
        assert result.recommended_values["channel_width_mhz"] > 20


class TestClientRedistribution:
    def test_no_recommendation_without_capacity_data(self):
        sector = SectorFactory()
        assert recommendations.generate_client_redistribution_recommendation(sector) is None

    def test_recommends_move_when_near_capacity_and_neighbor_has_headroom(self):
        tower = TowerSiteFactory(location=Point(-97.7431, 30.2672))
        overloaded = SectorFactory(tower_site=tower, azimuth_degrees=0, beamwidth_degrees=180)
        target = SectorFactory(tower_site=tower, azimuth_degrees=0, beamwidth_degrees=180)

        # Overloaded sector: rising fast toward capacity.
        _seed_rising_utilization(overloaded, days=15, per_day_increase=20)
        # Target sector: flat/stable, plenty of headroom.
        _seed_rising_utilization(target, days=15, per_day_increase=0)

        subscriber = SubscriberFactory(sector=overloaded, location=Point(-97.7431, 30.30))

        result = recommendations.generate_client_redistribution_recommendation(overloaded)

        assert result is not None
        assert result.recommendation_type == RecommendationType.CLIENT_REDISTRIBUTION
        assert result.related_sector_id == target.pk
        assert subscriber.pk in result.recommended_values["subscriber_ids_to_move"]


class TestSectorLoadBalancing:
    def test_no_recommendation_with_single_sector(self):
        tower = TowerSiteFactory()
        SectorFactory(tower_site=tower)
        assert recommendations.generate_sector_load_balancing_recommendation(tower) is None

    def test_no_recommendation_when_balanced(self):
        tower = TowerSiteFactory()
        busy = SectorFactory(tower_site=tower, azimuth_degrees=0, beamwidth_degrees=180)
        quiet = SectorFactory(tower_site=tower, azimuth_degrees=0, beamwidth_degrees=180)
        SubscriberFactory(sector=busy)
        SubscriberFactory(sector=quiet)

        assert recommendations.generate_sector_load_balancing_recommendation(tower) is None

    def test_recommends_move_when_imbalanced(self):
        tower = TowerSiteFactory(location=Point(-97.7431, 30.2672))
        busy = SectorFactory(tower_site=tower, azimuth_degrees=0, beamwidth_degrees=180)
        quiet = SectorFactory(tower_site=tower, azimuth_degrees=0, beamwidth_degrees=180)

        for _ in range(5):
            SubscriberFactory(sector=busy, location=Point(-97.7431, 30.30))

        result = recommendations.generate_sector_load_balancing_recommendation(tower)

        assert result is not None
        assert result.sector_id == busy.pk
        assert result.related_sector_id == quiet.pk


class TestFrequencyPlanning:
    def test_no_recommendation_without_overlap(self):
        tower = TowerSiteFactory()
        SectorFactory(tower_site=tower)
        assert recommendations.generate_frequency_planning_recommendation(tower) is None

    def test_recommends_change_for_worst_overlapping_sector(self):
        tower = TowerSiteFactory()
        sector_a = SectorFactory(tower_site=tower, center_frequency_mhz=5500, channel_width_mhz=20)
        SectorFactory(tower_site=tower, center_frequency_mhz=5505, channel_width_mhz=20)

        result = recommendations.generate_frequency_planning_recommendation(tower)

        assert result is not None
        assert result.recommendation_type == RecommendationType.FREQUENCY_PLANNING
        assert result.sector_id == sector_a.pk
