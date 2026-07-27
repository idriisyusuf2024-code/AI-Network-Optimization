import pytest
from django.contrib.gis.geos import Point

from apps.gis.services.coverage import destination_point, sector_coverage_polygon
from apps.towers.tests.factories import SectorFactory, TowerSiteFactory

pytestmark = pytest.mark.django_db


def test_destination_point_east_at_equator_matches_expected_longitude_shift():
    lon, lat = destination_point(0.0, 0.0, 90.0, 111.195)  # ~1 degree of longitude at the equator

    assert lat == pytest.approx(0.0, abs=1e-6)
    assert lon == pytest.approx(1.0, abs=1e-2)


def test_destination_point_north_increases_latitude_only():
    lon, lat = destination_point(10.0, 45.0, 0.0, 111.195)

    assert lon == pytest.approx(10.0, abs=1e-6)
    assert lat > 45.0


def test_sector_coverage_polygon_none_when_tower_has_no_location():
    tower = TowerSiteFactory(location=None)
    sector = SectorFactory(tower_site=tower)

    assert sector_coverage_polygon(sector) is None


def test_sector_coverage_polygon_none_when_sector_not_configured():
    sector = SectorFactory(tx_power_dbm=None)

    assert sector_coverage_polygon(sector) is None


def test_sector_coverage_polygon_returns_valid_wedge():
    tower = TowerSiteFactory(location=Point(-97.7431, 30.2672))
    sector = SectorFactory(tower_site=tower, azimuth_degrees=90, beamwidth_degrees=60)

    polygon = sector_coverage_polygon(sector)

    assert polygon is not None
    assert polygon.valid
    assert polygon.num_points >= 4
    # The tower's own location must be one of the ring's vertices (wedge apex).
    ring = polygon[0]
    assert (tower.location.x, tower.location.y) in [(pt[0], pt[1]) for pt in ring]


def test_sector_coverage_polygon_larger_power_yields_larger_area():
    tower = TowerSiteFactory(location=Point(-97.7431, 30.2672))
    low_power_sector = SectorFactory(tower_site=tower, tx_power_dbm=15.0)
    high_power_sector = SectorFactory(tower_site=tower, name="High Power Sector", tx_power_dbm=30.0)

    low_polygon = sector_coverage_polygon(low_power_sector)
    high_polygon = sector_coverage_polygon(high_power_sector)

    assert high_polygon.area > low_polygon.area
