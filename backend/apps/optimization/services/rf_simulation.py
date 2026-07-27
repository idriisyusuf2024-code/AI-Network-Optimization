"""Digital RF Twin — physics-based RF propagation simulation. Every core
formula here is standard RF engineering (the Friis/log-distance path-loss
models, great-circle bearing) rather than machine learning — unlike
Phase 3's ML pieces, this needs no training data to be trustworthy, just
correctly-documented assumptions filling the gaps where the schema
doesn't track every real-world input (antenna radiation patterns,
terrain, per-CPE gain).

"Never apply changes before simulation" is enforced at the schema level,
not just as a process step: `OptimizationRecommendation.simulation` is a
required FK to a row this module creates.
"""

from __future__ import annotations

import math

from django.contrib.gis.measure import D

from apps.customers.models import Subscriber
from apps.optimization.models import RFSimulation, SimulationType
from apps.towers.models import Sector

# --- Documented assumptions (the schema doesn't track every real-world
# input a full RF plan would use — these are reasonable, adjustable
# planning defaults, not fabricated precision). ---
DEFAULT_PATH_LOSS_EXPONENT = 2.5  # mostly-line-of-sight outdoor P2MP; 2.0=free space, 3-4=obstructed
DEFAULT_RX_SENSITIVITY_DBM = -75.0  # usable-link threshold (good CCQ), typical AirMax planning figure
DEFAULT_CPE_ANTENNA_GAIN_DBI = 15.0  # typical NanoBeam/LiteBeam gain; Device doesn't track per-unit gain
DEFAULT_CABLE_CONNECTOR_LOSS_DB = 1.0
THROUGHPUT_MBPS_PER_MHZ = 3.5  # simplified linear efficiency; real throughput needs per-chipset MCS
# tables this system doesn't have — flagged as a simplification, not exact.
NEARBY_TOWER_RADIUS_KM = 5.0  # towers farther apart can't realistically co-channel interfere at typical AirMax power


class SectorNotConfiguredForSimulationError(Exception):
    """Raised when a sector is missing channel_width_mhz/tx_power_dbm/
    antenna_gain_dbi/center_frequency_mhz — the RF Twin refuses to
    simulate rather than assume a value for RF hardware nobody has
    actually configured yet (same "don't fabricate a result" convention
    as Phase 3's InsufficientDataError).
    """


def free_space_path_loss_db(distance_km: float, frequency_mhz: float) -> float:
    """Friis transmission equation, in dB. Standard, not an approximation."""
    distance_km = max(distance_km, 0.001)
    return 20 * math.log10(distance_km) + 20 * math.log10(frequency_mhz) + 32.44


def log_distance_path_loss_db(
    distance_km: float,
    frequency_mhz: float,
    path_loss_exponent: float = DEFAULT_PATH_LOSS_EXPONENT,
    reference_distance_km: float = 1.0,
) -> float:
    """Log-distance path-loss model beyond the FSPL reference distance —
    the standard way to model realistic (non-vacuum) outdoor propagation.
    """
    distance_km = max(distance_km, 0.001)
    if distance_km <= reference_distance_km:
        return free_space_path_loss_db(distance_km, frequency_mhz)
    fspl_at_reference = free_space_path_loss_db(reference_distance_km, frequency_mhz)
    return fspl_at_reference + 10 * path_loss_exponent * math.log10(distance_km / reference_distance_km)


def solve_max_distance_km(
    max_path_loss_db: float,
    frequency_mhz: float,
    path_loss_exponent: float = DEFAULT_PATH_LOSS_EXPONENT,
    reference_distance_km: float = 1.0,
) -> float:
    """Invert the log-distance model: given a total path-loss budget, how
    far can the link go?
    """
    fspl_at_reference = free_space_path_loss_db(reference_distance_km, frequency_mhz)
    if max_path_loss_db <= fspl_at_reference:
        exponent = (max_path_loss_db - 20 * math.log10(frequency_mhz) - 32.44) / 20
        return max(10**exponent, 0.0)
    exponent = (max_path_loss_db - fspl_at_reference) / (10 * path_loss_exponent)
    return reference_distance_km * (10**exponent)


def coverage_radius_km(
    tx_power_dbm: float,
    antenna_gain_dbi: float,
    frequency_mhz: float,
    *,
    rx_sensitivity_dbm: float = DEFAULT_RX_SENSITIVITY_DBM,
    cpe_gain_dbi: float = DEFAULT_CPE_ANTENNA_GAIN_DBI,
    path_loss_exponent: float = DEFAULT_PATH_LOSS_EXPONENT,
) -> float:
    """Maximum usable link distance for a given link budget."""
    max_path_loss_budget = (
        tx_power_dbm + antenna_gain_dbi + cpe_gain_dbi - DEFAULT_CABLE_CONNECTOR_LOSS_DB - rx_sensitivity_dbm
    )
    return solve_max_distance_km(max_path_loss_budget, frequency_mhz, path_loss_exponent)


def _bearing_degrees(from_lon: float, from_lat: float, to_lon: float, to_lat: float) -> float:
    """Initial great-circle compass bearing from one point to another, 0-360."""
    lat1, lat2 = math.radians(from_lat), math.radians(to_lat)
    delta_lon = math.radians(to_lon - from_lon)
    x = math.sin(delta_lon) * math.cos(lat2)
    y = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(delta_lon)
    return (math.degrees(math.atan2(x, y)) + 360) % 360


def _within_beam(azimuth_degrees: float, beamwidth_degrees: float, bearing_degrees: float) -> bool:
    half = beamwidth_degrees / 2
    diff = (bearing_degrees - azimuth_degrees + 180) % 360 - 180  # normalize to [-180, 180]
    return abs(diff) <= half


def require_sector_configured(sector: Sector) -> None:
    missing = [
        name
        for name, value in (
            ("channel_width_mhz", sector.channel_width_mhz),
            ("tx_power_dbm", sector.tx_power_dbm),
            ("antenna_gain_dbi", sector.antenna_gain_dbi),
            ("center_frequency_mhz", sector.center_frequency_mhz),
        )
        if value is None
    ]
    if missing:
        raise SectorNotConfiguredForSimulationError(
            f"Sector {sector.pk} is missing {', '.join(missing)} — set these "
            f"(PATCH /api/v1/sectors/{sector.pk}/) before the RF Twin can simulate it."
        )


def subscribers_in_sector_beam(sector: Sector, radius_km: float) -> list[int]:
    """Subscribers within `radius_km` of the tower AND inside this
    sector's azimuth/beamwidth wedge — a sector covers a directional
    slice, not a full circle around the tower.
    """
    tower = sector.tower_site
    if tower.location is None:
        return []
    subscribers = Subscriber.objects.filter(
        location__isnull=False,
        location__distance_lte=(tower.location, D(km=radius_km)),
    )
    result = []
    for subscriber in subscribers:
        bearing = _bearing_degrees(
            tower.location.x, tower.location.y, subscriber.location.x, subscriber.location.y
        )
        if _within_beam(sector.azimuth_degrees, sector.beamwidth_degrees, bearing):
            result.append(subscriber.pk)
    return result


def channel_overlap_ratio(sector: Sector, center_frequency_mhz: float, channel_width_mhz: float) -> float:
    """Fraction (0-1) of the candidate channel's bandwidth that overlaps
    with the worst-overlapping nearby same-band sector — a real, simple
    frequency-planning heuristic, not a trained model. "Nearby" means the
    same tower, or another tower within NEARBY_TOWER_RADIUS_KM (skipped if
    either tower's coordinates aren't set, rather than assuming overlap).
    """
    if not channel_width_mhz:
        return 0.0

    half_width = channel_width_mhz / 2
    candidate_lo, candidate_hi = center_frequency_mhz - half_width, center_frequency_mhz + half_width

    tower = sector.tower_site
    candidates = (
        Sector.objects.filter(frequency_band=sector.frequency_band)
        .exclude(pk=sector.pk)
        .exclude(center_frequency_mhz__isnull=True)
        .exclude(channel_width_mhz__isnull=True)
        .select_related("tower_site")
    )

    max_overlap_mhz = 0.0
    for neighbor in candidates:
        is_same_tower = tower is not None and neighbor.tower_site_id == tower.pk
        is_nearby = is_same_tower
        if not is_same_tower and tower and tower.location and neighbor.tower_site.location:
            is_nearby = Sector.objects.filter(
                pk=neighbor.pk,
                tower_site__location__distance_lte=(tower.location, D(km=NEARBY_TOWER_RADIUS_KM)),
            ).exists()
        if not is_nearby:
            continue

        n_half = neighbor.channel_width_mhz / 2
        n_lo, n_hi = neighbor.center_frequency_mhz - n_half, neighbor.center_frequency_mhz + n_half
        overlap = max(0.0, min(candidate_hi, n_hi) - max(candidate_lo, n_lo))
        max_overlap_mhz = max(max_overlap_mhz, overlap)

    return min(max_overlap_mhz / channel_width_mhz, 1.0)


def _baseline_snapshot(sector: Sector) -> dict:
    return {
        "center_frequency_mhz": sector.center_frequency_mhz,
        "channel_width_mhz": sector.channel_width_mhz,
        "tx_power_dbm": sector.tx_power_dbm,
        "antenna_gain_dbi": sector.antenna_gain_dbi,
        "frequency_band": sector.frequency_band,
    }


def _simulate(
    sector: Sector,
    *,
    simulation_type: str,
    candidate_tx_power_dbm: float | None = None,
    candidate_channel_width_mhz: float | None = None,
    candidate_center_frequency_mhz: float | None = None,
) -> RFSimulation:
    require_sector_configured(sector)

    tx_power = candidate_tx_power_dbm if candidate_tx_power_dbm is not None else sector.tx_power_dbm
    width = candidate_channel_width_mhz if candidate_channel_width_mhz is not None else sector.channel_width_mhz
    center_freq = (
        candidate_center_frequency_mhz
        if candidate_center_frequency_mhz is not None
        else sector.center_frequency_mhz
    )

    baseline_radius = coverage_radius_km(sector.tx_power_dbm, sector.antenna_gain_dbi, sector.center_frequency_mhz)
    candidate_radius = coverage_radius_km(tx_power, sector.antenna_gain_dbi, center_freq)

    baseline_subscribers = set(subscribers_in_sector_beam(sector, baseline_radius))
    candidate_subscribers = set(subscribers_in_sector_beam(sector, candidate_radius))
    gained = sorted(candidate_subscribers - baseline_subscribers)
    lost = sorted(baseline_subscribers - candidate_subscribers)

    baseline_overlap = channel_overlap_ratio(sector, sector.center_frequency_mhz, sector.channel_width_mhz)
    candidate_overlap = channel_overlap_ratio(sector, center_freq, width)
    interference_reduction_percent = round((baseline_overlap - candidate_overlap) * 100, 1)

    baseline_throughput = sector.channel_width_mhz * THROUGHPUT_MBPS_PER_MHZ
    candidate_throughput = width * THROUGHPUT_MBPS_PER_MHZ
    throughput_improvement_percent = (
        round((candidate_throughput - baseline_throughput) / baseline_throughput * 100, 1)
        if baseline_throughput
        else 0.0
    )

    # Confidence is lower when we can't establish subscriber/neighbor
    # geography (no tower coordinates) — the coverage/interference math
    # still runs, it just can't be cross-checked against real geography.
    confidence = 0.9 if sector.tower_site.location else 0.5

    return RFSimulation.objects.create(
        sector=sector,
        simulation_type=simulation_type,
        input_parameters={
            "tx_power_dbm": tx_power,
            "channel_width_mhz": width,
            "center_frequency_mhz": center_freq,
        },
        baseline_snapshot=_baseline_snapshot(sector),
        simulated_results={
            "baseline_coverage_radius_km": round(baseline_radius, 3),
            "candidate_coverage_radius_km": round(candidate_radius, 3),
            "subscribers_gained_count": len(gained),
            "subscribers_lost_count": len(lost),
            "subscribers_gained": gained,
            "subscribers_lost": lost,
            "baselinechannel_overlap_ratio": round(baseline_overlap, 3),
            "candidatechannel_overlap_ratio": round(candidate_overlap, 3),
            "estimated_interference_reduction_percent": interference_reduction_percent,
            "estimated_throughput_improvement_percent": throughput_improvement_percent,
            "baseline_throughput_mbps_estimate": round(baseline_throughput, 1),
            "candidate_throughput_mbps_estimate": round(candidate_throughput, 1),
        },
        confidence_score=confidence,
    )


def simulate_power_change(sector: Sector, new_tx_power_dbm: float) -> RFSimulation:
    return _simulate(sector, simulation_type=SimulationType.POWER_CHANGE, candidate_tx_power_dbm=new_tx_power_dbm)


def simulate_channel_change(sector: Sector, new_center_frequency_mhz: float) -> RFSimulation:
    return _simulate(
        sector, simulation_type=SimulationType.CHANNEL_CHANGE, candidate_center_frequency_mhz=new_center_frequency_mhz
    )


def simulate_width_change(sector: Sector, new_channel_width_mhz: float) -> RFSimulation:
    return _simulate(
        sector, simulation_type=SimulationType.WIDTH_CHANGE, candidate_channel_width_mhz=new_channel_width_mhz
    )


def simulate_coverage(sector: Sector) -> RFSimulation:
    """Baseline-only simulation — no proposed change, just the sector's
    current coverage/interference state (used for ad-hoc "what does this
    sector look like right now" queries and as a sanity baseline).
    """
    return _simulate(sector, simulation_type=SimulationType.COVERAGE)
