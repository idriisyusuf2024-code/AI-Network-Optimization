"""Recommendation engine — turns Phase 3's signals (RF events, congestion
forecasts, health scores) into concrete, simulated proposals. Every
generator here either returns a persisted `OptimizationRecommendation`
(backed by an `RFSimulation`) or `None` if nothing actionable applies —
never a fabricated "recommendation" when the underlying signal is weak or
absent.
"""

from __future__ import annotations

from apps.analytics.models import HealthScore, RFEvent, RFEventType
from apps.analytics.services import congestion_capacity
from apps.analytics.services.features import InsufficientDataError
from apps.customers.models import Subscriber
from apps.devices.models import Device
from apps.optimization.models import OptimizationRecommendation, RecommendationType
from apps.optimization.services import rf_simulation, risk
from apps.optimization.services.rf_simulation import SectorNotConfiguredForSimulationError
from apps.towers.models import Sector

CHANNEL_SEARCH_OFFSETS_MHZ = [-40, -20, 20, 40, -60, 60]
MIN_OVERLAP_TO_TRIGGER_RECOMMENDATION = 0.15
MIN_OVERLAP_REDUCTION_TO_RECOMMEND = 0.10

MIN_RSSI_FACTOR_TO_TRIGGER_POWER_INCREASE = 50.0
MAX_TX_POWER_DBM = 30.0

MIN_CHANNEL_WIDTH_MHZ = 10
MAX_CHANNEL_WIDTH_MHZ = 40

NEAR_CAPACITY_DAYS_THRESHOLD = 14
LOAD_IMBALANCE_RATIO_THRESHOLD = 2.0


def _has_active_interference_event(sector: Sector) -> bool:
    return RFEvent.objects.filter(
        sector=sector, event_type=RFEventType.INTERFERENCE, resolved_at__isnull=True
    ).exists()


def _find_best_channel(sector: Sector, center_frequency_mhz: float, channel_width_mhz: float) -> tuple[float | None, float, float]:
    """Search a handful of candidate center frequencies around the current
    one and return (best_frequency_or_None, baseline_overlap, best_overlap).
    Not an exhaustive real channel plan (this system doesn't have one per
    band with full confidence) — a defensible, simple search, not a
    fabricated precise channel table.
    """
    baseline_overlap = rf_simulation.channel_overlap_ratio(sector, center_frequency_mhz, channel_width_mhz)
    best_frequency = None
    best_overlap = baseline_overlap
    for offset in CHANNEL_SEARCH_OFFSETS_MHZ:
        candidate_frequency = center_frequency_mhz + offset
        candidate_overlap = rf_simulation.channel_overlap_ratio(sector, candidate_frequency, channel_width_mhz)
        if candidate_overlap < best_overlap:
            best_overlap = candidate_overlap
            best_frequency = candidate_frequency
    return best_frequency, baseline_overlap, best_overlap


def generate_channel_selection_recommendation(sector: Sector) -> OptimizationRecommendation | None:
    try:
        rf_simulation.require_sector_configured(sector)
    except SectorNotConfiguredForSimulationError:
        return None

    best_frequency, baseline_overlap, best_overlap = _find_best_channel(
        sector, sector.center_frequency_mhz, sector.channel_width_mhz
    )
    if baseline_overlap < MIN_OVERLAP_TO_TRIGGER_RECOMMENDATION:
        return None
    if best_frequency is None or (baseline_overlap - best_overlap) < MIN_OVERLAP_REDUCTION_TO_RECOMMEND:
        return None

    simulation = rf_simulation.simulate_channel_change(sector, best_frequency)
    is_reactive = _has_active_interference_event(sector)

    current_values = {"center_frequency_mhz": sector.center_frequency_mhz, "frequency_band": sector.frequency_band}
    recommended_values = {"center_frequency_mhz": best_frequency, "frequency_band": sector.frequency_band}

    risk_level, risk_factors = risk.assess_risk(
        RecommendationType.CHANNEL_SELECTION,
        current_values,
        recommended_values,
        simulation_confidence=simulation.confidence_score,
        is_reactive=is_reactive,
    )

    return OptimizationRecommendation.objects.create(
        sector=sector,
        simulation=simulation,
        recommendation_type=RecommendationType.CHANNEL_SELECTION,
        current_values=current_values,
        recommended_values=recommended_values,
        expected_improvement={
            "interference_reduction_percent": simulation.simulated_results["estimated_interference_reduction_percent"],
        },
        confidence_score=simulation.confidence_score,
        risk_level=risk_level,
        risk_factors=risk_factors,
        rollback_plan={
            "revert_to": current_values,
            "notes": "Restore original center_frequency_mhz via the same config-push mechanism.",
        },
    )


def generate_tx_power_recommendation(sector: Sector) -> OptimizationRecommendation | None:
    try:
        rf_simulation.require_sector_configured(sector)
    except SectorNotConfiguredForSimulationError:
        return None

    device_ids = list(Device.objects.filter(sector=sector).values_list("pk", flat=True))
    if not device_ids:
        return None

    rssi_factors = []
    for device_id in device_ids:
        score = HealthScore.objects.filter(device_id=device_id).order_by("-computed_at").first()
        if score and "rssi" in score.factors:
            rssi_factors.append(score.factors["rssi"])
    if not rssi_factors:
        return None

    average_rssi_factor = sum(rssi_factors) / len(rssi_factors)
    if average_rssi_factor >= MIN_RSSI_FACTOR_TO_TRIGGER_POWER_INCREASE:
        return None
    if sector.tx_power_dbm >= MAX_TX_POWER_DBM:
        return None

    power_increase = 6.0 if average_rssi_factor < 30 else 3.0
    new_power = min(sector.tx_power_dbm + power_increase, MAX_TX_POWER_DBM)
    if new_power <= sector.tx_power_dbm:
        return None

    simulation = rf_simulation.simulate_power_change(sector, new_power)

    current_values = {"tx_power_dbm": sector.tx_power_dbm}
    recommended_values = {"tx_power_dbm": new_power}

    # Directly physical: a power change of X dB shifts received signal at
    # every point (including every existing subscriber) by X dB.
    actual_increase = new_power - sector.tx_power_dbm

    risk_level, risk_factors = risk.assess_risk(
        RecommendationType.TX_POWER,
        current_values,
        recommended_values,
        simulation_confidence=simulation.confidence_score,
        is_reactive=True,  # triggered by a confirmed poor-signal health signal, not exploratory
    )

    return OptimizationRecommendation.objects.create(
        sector=sector,
        simulation=simulation,
        recommendation_type=RecommendationType.TX_POWER,
        current_values=current_values,
        recommended_values=recommended_values,
        expected_improvement={
            "average_rssi_improvement_db": actual_increase,
            "coverage_radius_change_km": round(
                simulation.simulated_results["candidate_coverage_radius_km"]
                - simulation.simulated_results["baseline_coverage_radius_km"],
                3,
            ),
        },
        confidence_score=simulation.confidence_score,
        risk_level=risk_level,
        risk_factors=risk_factors,
        rollback_plan={
            "revert_to": current_values,
            "notes": "Restore original tx_power_dbm via the same config-push mechanism.",
        },
    )


def generate_channel_width_recommendation(sector: Sector) -> OptimizationRecommendation | None:
    try:
        rf_simulation.require_sector_configured(sector)
    except SectorNotConfiguredForSimulationError:
        return None

    has_interference = _has_active_interference_event(sector)
    current_width = sector.channel_width_mhz

    new_width = None
    is_reactive = False
    if has_interference and current_width > MIN_CHANNEL_WIDTH_MHZ:
        new_width = max(current_width // 2, MIN_CHANNEL_WIDTH_MHZ)
        is_reactive = True
    else:
        try:
            trend = congestion_capacity.analyze_trend(sector)
        except InsufficientDataError:
            trend = None
        if trend and trend.details.get("direction") == "rising" and current_width < MAX_CHANNEL_WIDTH_MHZ:
            new_width = min(current_width * 2, MAX_CHANNEL_WIDTH_MHZ)

    if new_width is None or new_width == current_width:
        return None

    simulation = rf_simulation.simulate_width_change(sector, new_width)

    current_values = {"channel_width_mhz": current_width}
    recommended_values = {"channel_width_mhz": new_width}

    risk_level, risk_factors = risk.assess_risk(
        RecommendationType.CHANNEL_WIDTH,
        current_values,
        recommended_values,
        simulation_confidence=simulation.confidence_score,
        is_reactive=is_reactive,
    )

    return OptimizationRecommendation.objects.create(
        sector=sector,
        simulation=simulation,
        recommendation_type=RecommendationType.CHANNEL_WIDTH,
        current_values=current_values,
        recommended_values=recommended_values,
        expected_improvement={
            "throughput_improvement_percent": simulation.simulated_results["estimated_throughput_improvement_percent"],
            "interference_reduction_percent": simulation.simulated_results["estimated_interference_reduction_percent"],
        },
        confidence_score=simulation.confidence_score,
        risk_level=risk_level,
        risk_factors=risk_factors,
        rollback_plan={
            "revert_to": current_values,
            "notes": "Restore original channel_width_mhz via the same config-push mechanism.",
        },
    )


def _movable_subscribers(source: Sector, target: Sector) -> list[int]:
    rf_simulation.require_sector_configured(source)
    rf_simulation.require_sector_configured(target)

    source_radius = rf_simulation.coverage_radius_km(source.tx_power_dbm, source.antenna_gain_dbi, source.center_frequency_mhz)
    target_radius = rf_simulation.coverage_radius_km(target.tx_power_dbm, target.antenna_gain_dbi, target.center_frequency_mhz)

    source_subscribers = set(rf_simulation.subscribers_in_sector_beam(source, source_radius))
    target_reachable = set(rf_simulation.subscribers_in_sector_beam(target, target_radius))
    return sorted(source_subscribers & target_reachable)


def generate_client_redistribution_recommendation(sector: Sector) -> OptimizationRecommendation | None:
    try:
        capacity_prediction = congestion_capacity.forecast_capacity(sector)
    except InsufficientDataError:
        return None

    days_to_capacity = capacity_prediction.predicted_value
    if days_to_capacity is None or days_to_capacity > NEAR_CAPACITY_DAYS_THRESHOLD:
        return None

    best_target = None
    best_headroom_days = -1.0
    for candidate in Sector.objects.filter(tower_site=sector.tower_site).exclude(pk=sector.pk):
        try:
            candidate_capacity = congestion_capacity.forecast_capacity(candidate)
        except InsufficientDataError:
            continue
        candidate_days = candidate_capacity.predicted_value
        headroom = candidate_days if candidate_days is not None else float("inf")
        if headroom > NEAR_CAPACITY_DAYS_THRESHOLD and headroom > best_headroom_days:
            best_target = candidate
            best_headroom_days = headroom

    if best_target is None:
        return None

    try:
        movable_ids = _movable_subscribers(sector, best_target)
    except SectorNotConfiguredForSimulationError:
        return None
    if not movable_ids:
        return None

    simulation = rf_simulation.simulate_coverage(sector)
    subscriber_count = Subscriber.objects.filter(sector=sector).count()

    current_values = {"subscriber_count": subscriber_count, "days_to_capacity": days_to_capacity}
    recommended_values = {"subscriber_ids_to_move": movable_ids, "target_sector_id": best_target.pk}

    risk_level, risk_factors = risk.assess_risk(
        RecommendationType.CLIENT_REDISTRIBUTION,
        current_values,
        recommended_values,
        simulation_confidence=simulation.confidence_score,
        is_reactive=True,
    )

    return OptimizationRecommendation.objects.create(
        sector=sector,
        related_sector=best_target,
        simulation=simulation,
        recommendation_type=RecommendationType.CLIENT_REDISTRIBUTION,
        current_values=current_values,
        recommended_values=recommended_values,
        expected_improvement={
            "subscribers_relocatable": len(movable_ids),
            "congestion_relief": "reduces load on the near-capacity sector",
        },
        confidence_score=simulation.confidence_score,
        risk_level=risk_level,
        risk_factors=risk_factors,
        rollback_plan={"notes": "Reassign moved subscribers' Device.sector back to the original sector."},
    )


def generate_sector_load_balancing_recommendation(tower_site) -> OptimizationRecommendation | None:
    sectors = list(Sector.objects.filter(tower_site=tower_site))
    if len(sectors) < 2:
        return None

    utilization = {sector.pk: Subscriber.objects.filter(sector=sector).count() for sector in sectors}
    if not any(utilization.values()):
        return None

    busiest = max(sectors, key=lambda s: utilization[s.pk])
    least_busy = min(sectors, key=lambda s: utilization[s.pk])
    if busiest.pk == least_busy.pk:
        return None

    imbalance_ratio = utilization[busiest.pk] / max(utilization[least_busy.pk], 1)
    if imbalance_ratio < LOAD_IMBALANCE_RATIO_THRESHOLD:
        return None

    try:
        movable_ids = _movable_subscribers(busiest, least_busy)
    except SectorNotConfiguredForSimulationError:
        return None
    if not movable_ids:
        return None

    simulation = rf_simulation.simulate_coverage(busiest)

    current_values = {"subscriber_count": utilization[busiest.pk], "imbalance_ratio": round(imbalance_ratio, 2)}
    recommended_values = {"subscriber_ids_to_move": movable_ids, "target_sector_id": least_busy.pk}

    risk_level, risk_factors = risk.assess_risk(
        RecommendationType.SECTOR_LOAD_BALANCING,
        current_values,
        recommended_values,
        simulation_confidence=simulation.confidence_score,
        is_reactive=False,
    )

    return OptimizationRecommendation.objects.create(
        sector=busiest,
        related_sector=least_busy,
        simulation=simulation,
        recommendation_type=RecommendationType.SECTOR_LOAD_BALANCING,
        current_values=current_values,
        recommended_values=recommended_values,
        expected_improvement={
            "subscribers_relocatable": len(movable_ids),
            "imbalance_ratio_before": round(imbalance_ratio, 2),
        },
        confidence_score=simulation.confidence_score,
        risk_level=risk_level,
        risk_factors=risk_factors,
        rollback_plan={"notes": "Reassign moved subscribers' Device.sector back to the original (busiest) sector."},
    )


def generate_frequency_planning_recommendation(tower_site) -> OptimizationRecommendation | None:
    """Tower-wide version of channel selection: finds the single
    worst-overlapping sector on the tower and proposes its best available
    channel, framed as a site-wide frequency-planning action rather than
    a single-sector fix.
    """
    worst_sector = None
    worst_overlap = 0.0
    for sector in Sector.objects.filter(tower_site=tower_site):
        try:
            rf_simulation.require_sector_configured(sector)
        except SectorNotConfiguredForSimulationError:
            continue
        overlap = rf_simulation.channel_overlap_ratio(sector, sector.center_frequency_mhz, sector.channel_width_mhz)
        if overlap > worst_overlap:
            worst_overlap = overlap
            worst_sector = sector

    if worst_sector is None or worst_overlap < MIN_OVERLAP_TO_TRIGGER_RECOMMENDATION:
        return None

    best_frequency, _baseline, best_overlap = _find_best_channel(
        worst_sector, worst_sector.center_frequency_mhz, worst_sector.channel_width_mhz
    )
    if best_frequency is None or (worst_overlap - best_overlap) < MIN_OVERLAP_REDUCTION_TO_RECOMMEND:
        return None

    simulation = rf_simulation.simulate_channel_change(worst_sector, best_frequency)

    current_values = {
        "center_frequency_mhz": worst_sector.center_frequency_mhz,
        "tower_wide_worst_overlap_ratio": round(worst_overlap, 3),
    }
    recommended_values = {"center_frequency_mhz": best_frequency}

    risk_level, risk_factors = risk.assess_risk(
        RecommendationType.FREQUENCY_PLANNING,
        current_values,
        recommended_values,
        simulation_confidence=simulation.confidence_score,
        is_reactive=True,
    )

    return OptimizationRecommendation.objects.create(
        sector=worst_sector,
        simulation=simulation,
        recommendation_type=RecommendationType.FREQUENCY_PLANNING,
        current_values=current_values,
        recommended_values=recommended_values,
        expected_improvement={
            "interference_reduction_percent": simulation.simulated_results["estimated_interference_reduction_percent"],
            "tower_wide_worst_overlap_before": round(worst_overlap, 3),
        },
        confidence_score=simulation.confidence_score,
        risk_level=risk_level,
        risk_factors=risk_factors,
        rollback_plan={
            "revert_to": {"center_frequency_mhz": worst_sector.center_frequency_mhz},
            "notes": "Restore original center_frequency_mhz via the same config-push mechanism.",
        },
    )
