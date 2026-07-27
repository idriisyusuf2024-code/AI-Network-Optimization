"""Risk assessment for optimization recommendations — a documented
heuristic (magnitude of change + simulation confidence + reactive vs.
proactive context), not a trained model. Every recommendation stores
`risk_factors` alongside `risk_level` so the reasoning stays visible
rather than just the verdict.
"""

from __future__ import annotations

from apps.optimization.models import RecommendationType, RiskLevel

_RISK_ORDER = [RiskLevel.LOW, RiskLevel.MEDIUM, RiskLevel.HIGH, RiskLevel.CRITICAL]


def _step(level: str, delta: int) -> str:
    index = _RISK_ORDER.index(level)
    return _RISK_ORDER[max(0, min(index + delta, len(_RISK_ORDER) - 1))]


def _magnitude_risk_tx_power(current_values: dict, recommended_values: dict) -> str:
    # 3dB = double the power, 6dB = 4x — real, meaningful RF thresholds.
    delta = abs((recommended_values.get("tx_power_dbm") or 0) - (current_values.get("tx_power_dbm") or 0))
    if delta >= 6:
        return RiskLevel.HIGH
    if delta >= 3:
        return RiskLevel.MEDIUM
    return RiskLevel.LOW


def _magnitude_risk_channel_width(current_values: dict, recommended_values: dict) -> str:
    current = current_values.get("channel_width_mhz") or 1
    recommended = recommended_values.get("channel_width_mhz") or current
    ratio = max(recommended / current, current / recommended)
    if ratio >= 2.0:
        return RiskLevel.HIGH
    if ratio >= 1.5:
        return RiskLevel.MEDIUM
    return RiskLevel.LOW


def _magnitude_risk_channel_selection(current_values: dict, recommended_values: dict) -> str:
    if current_values.get("frequency_band") != recommended_values.get("frequency_band"):
        return RiskLevel.HIGH  # switching bands entirely is the most disruptive channel change
    if current_values.get("center_frequency_mhz") != recommended_values.get("center_frequency_mhz"):
        return RiskLevel.MEDIUM
    return RiskLevel.LOW


def _magnitude_risk_redistribution(current_values: dict, recommended_values: dict) -> str:
    total = current_values.get("subscriber_count") or 0
    moved = len(recommended_values.get("subscriber_ids_to_move") or [])
    if total == 0:
        return RiskLevel.MEDIUM
    proportion = moved / total
    if proportion >= 0.3:
        return RiskLevel.HIGH
    if proportion >= 0.1:
        return RiskLevel.MEDIUM
    return RiskLevel.LOW


_MAGNITUDE_ASSESSORS = {
    RecommendationType.TX_POWER: _magnitude_risk_tx_power,
    RecommendationType.CHANNEL_WIDTH: _magnitude_risk_channel_width,
    RecommendationType.CHANNEL_SELECTION: _magnitude_risk_channel_selection,
    RecommendationType.FREQUENCY_PLANNING: _magnitude_risk_channel_selection,
    RecommendationType.CLIENT_REDISTRIBUTION: _magnitude_risk_redistribution,
    RecommendationType.SECTOR_LOAD_BALANCING: _magnitude_risk_redistribution,
}


def assess_risk(
    recommendation_type: str,
    current_values: dict,
    recommended_values: dict,
    *,
    simulation_confidence: float,
    is_reactive: bool = False,
) -> tuple[str, dict]:
    """Returns (risk_level, risk_factors). `risk_factors` documents which
    inputs drove the verdict, so it's visible to whoever reviews the
    recommendation, not just the final label.

    `is_reactive=True` (this recommendation responds to a confirmed
    Phase 3 RFEvent, not a proactive/exploratory suggestion) reduces the
    level by one step — the status quo is already known-bad, so change is
    comparatively safer than leaving a confirmed problem unaddressed.
    Low simulation confidence raises the level by one step instead.
    """
    assessor = _MAGNITUDE_ASSESSORS.get(recommendation_type)
    magnitude_risk = assessor(current_values, recommended_values) if assessor else RiskLevel.MEDIUM

    level = magnitude_risk
    confidence_penalty_applied = simulation_confidence < 0.7
    if confidence_penalty_applied:
        level = _step(level, 1)

    if is_reactive:
        level = _step(level, -1)

    risk_factors = {
        "magnitude_risk": magnitude_risk,
        "simulation_confidence": simulation_confidence,
        "confidence_penalty_applied": confidence_penalty_applied,
        "is_reactive": is_reactive,
        "reactive_discount_applied": is_reactive,
    }
    return level, risk_factors
