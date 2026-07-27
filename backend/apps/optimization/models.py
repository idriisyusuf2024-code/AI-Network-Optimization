from django.conf import settings
from django.db import models


class RecommendationType(models.TextChoices):
    CHANNEL_SELECTION = "channel_selection", "Channel Selection"
    TX_POWER = "tx_power", "Transmit Power"
    CHANNEL_WIDTH = "channel_width", "Channel Width"
    CLIENT_REDISTRIBUTION = "client_redistribution", "Client Redistribution"
    SECTOR_LOAD_BALANCING = "sector_load_balancing", "Sector Load Balancing"
    FREQUENCY_PLANNING = "frequency_planning", "Frequency Planning"


class RiskLevel(models.TextChoices):
    LOW = "low", "Low"
    MEDIUM = "medium", "Medium"
    HIGH = "high", "High"
    CRITICAL = "critical", "Critical"


class RecommendationStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    APPROVED = "approved", "Approved"
    REJECTED = "rejected", "Rejected"
    APPLIED = "applied", "Applied"
    ROLLED_BACK = "rolled_back", "Rolled Back"
    EXPIRED = "expired", "Expired"


class SimulationType(models.TextChoices):
    CHANNEL_CHANGE = "channel_change", "Channel Change"
    POWER_CHANGE = "power_change", "Power Change"
    WIDTH_CHANGE = "width_change", "Width Change"
    COVERAGE = "coverage", "Coverage"


class RFSimulation(models.Model):
    """A single Digital RF Twin run: the proposed input parameters, the
    sector's state at that moment, and the simulated results.
    `OptimizationRecommendation.simulation` is a required FK to one of
    these (`on_delete=PROTECT`) — no recommendation can exist, or survive
    the deletion of its backing simulation, without one. This is how
    "never apply changes before simulation" is enforced at the schema
    level rather than left as a process step someone could skip.
    """

    sector = models.ForeignKey("towers.Sector", on_delete=models.CASCADE, related_name="rf_simulations")
    simulation_type = models.CharField(max_length=20, choices=SimulationType.choices)
    input_parameters = models.JSONField(default=dict, help_text="Proposed channel/power/width etc. being simulated")
    baseline_snapshot = models.JSONField(
        default=dict, help_text="Sector's current state captured at simulation time"
    )
    simulated_results = models.JSONField(
        default=dict, help_text="Coverage/interference/throughput/subscriber-impact output"
    )
    confidence_score = models.FloatField(help_text="0-1")
    computed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-computed_at"]
        indexes = [
            models.Index(fields=["sector", "-computed_at"]),
            models.Index(fields=["simulation_type"]),
        ]

    def __str__(self):
        return f"RFSimulation({self.simulation_type}, sector={self.sector_id}) @ {self.computed_at:%Y-%m-%d %H:%M}"


class OptimizationRecommendation(models.Model):
    sector = models.ForeignKey(
        "towers.Sector", on_delete=models.CASCADE, related_name="optimization_recommendations"
    )
    related_sector = models.ForeignKey(
        "towers.Sector",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="+",
        help_text="For redistribution/load-balancing recommendations: the sector clients would move to/from.",
    )
    simulation = models.ForeignKey(
        RFSimulation,
        on_delete=models.PROTECT,
        related_name="recommendations",
        help_text="Required — a recommendation cannot exist without a simulation behind it.",
    )
    recommendation_type = models.CharField(max_length=32, choices=RecommendationType.choices)
    current_values = models.JSONField(default=dict)
    recommended_values = models.JSONField(default=dict)
    expected_improvement = models.JSONField(default=dict)
    confidence_score = models.FloatField(help_text="0-1")
    risk_level = models.CharField(max_length=10, choices=RiskLevel.choices)
    risk_factors = models.JSONField(default=dict, blank=True)
    rollback_plan = models.JSONField(default=dict)
    status = models.CharField(
        max_length=15, choices=RecommendationStatus.choices, default=RecommendationStatus.PENDING
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["sector", "-created_at"]),
            models.Index(fields=["recommendation_type"]),
            models.Index(fields=["status"]),
        ]

    def __str__(self):
        return f"OptimizationRecommendation({self.recommendation_type}, sector={self.sector_id}, {self.status})"
