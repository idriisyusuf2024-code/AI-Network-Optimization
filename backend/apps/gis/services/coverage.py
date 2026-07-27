"""Sector coverage-area geometry — turns a sector's azimuth/beamwidth and
the Digital RF Twin's coverage-radius output (`apps.optimization.services
.rf_simulation.coverage_radius_km`) into an actual directional polygon
(a "wedge") that can be dropped on a map. Standard spherical-earth
geodesy, not an approximation that needs justifying.
"""

from __future__ import annotations

import math

from django.contrib.gis.geos import Polygon

from apps.optimization.services.rf_simulation import coverage_radius_km

EARTH_RADIUS_KM = 6371.0088
_ARC_STEP_DEGREES = 5


def destination_point(lon: float, lat: float, bearing_degrees: float, distance_km: float) -> tuple[float, float]:
    """Given a start point, initial bearing, and great-circle distance,
    find the destination point — the forward complement to
    `rf_simulation._bearing_degrees` (which only computes the bearing
    between two already-known points).
    """
    angular_distance = distance_km / EARTH_RADIUS_KM
    lat1 = math.radians(lat)
    bearing = math.radians(bearing_degrees)

    lat2 = math.asin(
        math.sin(lat1) * math.cos(angular_distance) + math.cos(lat1) * math.sin(angular_distance) * math.cos(bearing)
    )
    lon2 = math.radians(lon) + math.atan2(
        math.sin(bearing) * math.sin(angular_distance) * math.cos(lat1),
        math.cos(angular_distance) - math.sin(lat1) * math.sin(lat2),
    )
    return math.degrees(lon2), math.degrees(lat2)


def sector_coverage_polygon(sector) -> Polygon | None:
    """Directional wedge polygon for `sector`'s current coverage — `None`
    (never raised) if the sector isn't RF-configured or its tower has no
    coordinates, so a map endpoint can simply omit what it can't honestly
    compute rather than failing the whole request.
    """
    tower = sector.tower_site
    if tower.location is None:
        return None
    if sector.tx_power_dbm is None or sector.antenna_gain_dbi is None or sector.center_frequency_mhz is None:
        return None

    radius_km = coverage_radius_km(sector.tx_power_dbm, sector.antenna_gain_dbi, sector.center_frequency_mhz)
    half_beamwidth = sector.beamwidth_degrees / 2
    start_angle = sector.azimuth_degrees - half_beamwidth
    end_angle = sector.azimuth_degrees + half_beamwidth

    steps = max(2, math.ceil((end_angle - start_angle) / _ARC_STEP_DEGREES))
    center_lon, center_lat = tower.location.x, tower.location.y

    ring_points = [(center_lon, center_lat)]
    for i in range(steps + 1):
        angle = start_angle + (end_angle - start_angle) * i / steps
        ring_points.append(destination_point(center_lon, center_lat, angle % 360, radius_km))
    ring_points.append((center_lon, center_lat))

    return Polygon(ring_points, srid=4326)
