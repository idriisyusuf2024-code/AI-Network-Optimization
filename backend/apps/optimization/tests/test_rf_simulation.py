import pytest
from django.contrib.gis.geos import Point

from apps.optimization.models import RFSimulation, SimulationType
from apps.optimization.services import rf_simulation
from apps.optimization.services.rf_simulation import SectorNotConfiguredForSimulationError
from apps.towers.tests.factories import SectorFactory, TowerSiteFactory
from apps.customers.tests.factories import SubscriberFactory

pytestmark = pytest.mark.django_db


def test_free_space_path_loss_increases_with_distance():
    near = rf_simulation.free_space_path_loss_db(1, 5500)
    far = rf_simulation.free_space_path_loss_db(10, 5500)
    assert far > near


def test_free_space_path_loss_increases_with_frequency():
    low_freq = rf_simulation.free_space_path_loss_db(5, 900)
    high_freq = rf_simulation.free_space_path_loss_db(5, 5500)
    assert high_freq > low_freq


def test_coverage_radius_grows_with_more_power():
    low_power_radius = rf_simulation.coverage_radius_km(20, 20, 5500)
    high_power_radius = rf_simulation.coverage_radius_km(30, 20, 5500)
    assert high_power_radius > low_power_radius


def test_coverage_radius_shrinks_with_higher_frequency():
    radius_5ghz = rf_simulation.coverage_radius_km(24, 20, 5500)
    radius_900mhz = rf_simulation.coverage_radius_km(24, 20, 900)
    assert radius_900mhz > radius_5ghz


def test_require_sector_configured_raises_when_fields_missing():
    sector = SectorFactory(tx_power_dbm=None)
    with pytest.raises(SectorNotConfiguredForSimulationError):
        rf_simulation.require_sector_configured(sector)


def test_require_sector_configured_passes_when_fully_configured():
    sector = SectorFactory()
    rf_simulation.require_sector_configured(sector)  # should not raise


def test_within_beam_handles_wraparound():
    assert rf_simulation._within_beam(azimuth_degrees=350, beamwidth_degrees=60, bearing_degrees=10) is True
    assert rf_simulation._within_beam(azimuth_degrees=350, beamwidth_degrees=60, bearing_degrees=180) is False


def test_bearing_degrees_due_north_and_east():
    # Due north: same longitude, higher latitude.
    north_bearing = rf_simulation._bearing_degrees(0, 0, 0, 1)
    assert north_bearing == pytest.approx(0, abs=1)
    # Due east: same latitude, higher longitude.
    east_bearing = rf_simulation._bearing_degrees(0, 0, 1, 0)
    assert east_bearing == pytest.approx(90, abs=1)


def test_channel_overlap_ratio_detects_overlapping_neighbor():
    tower = TowerSiteFactory()
    sector = SectorFactory(tower_site=tower, center_frequency_mhz=5500, channel_width_mhz=20)
    SectorFactory(tower_site=tower, center_frequency_mhz=5505, channel_width_mhz=20)  # heavily overlapping

    overlap = rf_simulation.channel_overlap_ratio(sector, 5500, 20)

    assert overlap > 0.5


def test_channel_overlap_ratio_zero_when_no_neighbors():
    sector = SectorFactory()
    assert rf_simulation.channel_overlap_ratio(sector, sector.center_frequency_mhz, sector.channel_width_mhz) == 0.0


def test_subscribers_in_sector_beam_respects_distance_and_direction():
    tower = TowerSiteFactory(location=Point(-97.7431, 30.2672))
    sector = SectorFactory(tower_site=tower, azimuth_degrees=0, beamwidth_degrees=60)  # facing north

    in_beam_subscriber = SubscriberFactory(location=Point(-97.7431, 30.30))  # north of tower, close
    behind_subscriber = SubscriberFactory(location=Point(-97.7431, 30.24))  # south of tower — outside the beam
    far_subscriber = SubscriberFactory(location=Point(-97.7431, 32.0))  # north but very far away

    result = rf_simulation.subscribers_in_sector_beam(sector, radius_km=10)

    assert in_beam_subscriber.pk in result
    assert behind_subscriber.pk not in result
    assert far_subscriber.pk not in result


def test_simulate_power_change_persists_simulation_with_higher_coverage():
    sector = SectorFactory(tx_power_dbm=20)

    simulation = rf_simulation.simulate_power_change(sector, 28)

    assert RFSimulation.objects.filter(pk=simulation.pk).exists()
    assert simulation.simulation_type == SimulationType.POWER_CHANGE
    assert (
        simulation.simulated_results["candidate_coverage_radius_km"]
        > simulation.simulated_results["baseline_coverage_radius_km"]
    )


def test_simulate_width_change_reflects_throughput_tradeoff():
    sector = SectorFactory(channel_width_mhz=20)

    simulation = rf_simulation.simulate_width_change(sector, 40)

    assert simulation.simulated_results["estimated_throughput_improvement_percent"] > 0


def test_simulate_raises_for_unconfigured_sector():
    sector = SectorFactory(antenna_gain_dbi=None)
    with pytest.raises(SectorNotConfiguredForSimulationError):
        rf_simulation.simulate_coverage(sector)
