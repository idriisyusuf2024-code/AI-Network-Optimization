from apps.optimization.models import RecommendationType, RiskLevel
from apps.optimization.services import risk


def test_small_power_change_is_low_risk():
    level, factors = risk.assess_risk(
        RecommendationType.TX_POWER, {"tx_power_dbm": 24}, {"tx_power_dbm": 26}, simulation_confidence=0.9
    )
    assert level == RiskLevel.LOW
    assert factors["magnitude_risk"] == RiskLevel.LOW


def test_large_power_change_is_high_risk():
    level, _factors = risk.assess_risk(
        RecommendationType.TX_POWER, {"tx_power_dbm": 20}, {"tx_power_dbm": 30}, simulation_confidence=0.9
    )
    assert level == RiskLevel.HIGH


def test_low_confidence_steps_risk_up():
    high_confidence_level, _ = risk.assess_risk(
        RecommendationType.TX_POWER, {"tx_power_dbm": 24}, {"tx_power_dbm": 26}, simulation_confidence=0.9
    )
    low_confidence_level, factors = risk.assess_risk(
        RecommendationType.TX_POWER, {"tx_power_dbm": 24}, {"tx_power_dbm": 26}, simulation_confidence=0.4
    )
    assert factors["confidence_penalty_applied"] is True
    assert risk._RISK_ORDER.index(low_confidence_level) > risk._RISK_ORDER.index(high_confidence_level)


def test_reactive_steps_risk_down():
    proactive_level, _ = risk.assess_risk(
        RecommendationType.TX_POWER, {"tx_power_dbm": 20}, {"tx_power_dbm": 30}, simulation_confidence=0.9
    )
    reactive_level, factors = risk.assess_risk(
        RecommendationType.TX_POWER,
        {"tx_power_dbm": 20},
        {"tx_power_dbm": 30},
        simulation_confidence=0.9,
        is_reactive=True,
    )
    assert factors["reactive_discount_applied"] is True
    assert risk._RISK_ORDER.index(reactive_level) < risk._RISK_ORDER.index(proactive_level)


def test_band_switch_is_always_high_risk():
    level, _factors = risk.assess_risk(
        RecommendationType.CHANNEL_SELECTION,
        {"frequency_band": "5ghz", "center_frequency_mhz": 5500},
        {"frequency_band": "6ghz", "center_frequency_mhz": 6100},
        simulation_confidence=0.95,
    )
    assert level == RiskLevel.HIGH


def test_redistribution_risk_scales_with_proportion_moved():
    small_move_level, _ = risk.assess_risk(
        RecommendationType.CLIENT_REDISTRIBUTION,
        {"subscriber_count": 100},
        {"subscriber_ids_to_move": list(range(5))},
        simulation_confidence=0.9,
    )
    large_move_level, _ = risk.assess_risk(
        RecommendationType.CLIENT_REDISTRIBUTION,
        {"subscriber_count": 100},
        {"subscriber_ids_to_move": list(range(40))},
        simulation_confidence=0.9,
    )
    assert small_move_level == RiskLevel.LOW
    assert large_move_level == RiskLevel.HIGH
