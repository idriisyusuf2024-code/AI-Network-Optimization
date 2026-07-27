from django.db import models


class PredictionType(models.TextChoices):
    CONGESTION = "congestion", "Congestion"
    TREND = "trend", "Trend"
    CAPACITY_FORECAST = "capacity_forecast", "Capacity Forecast"
    HARDWARE_FAILURE = "hardware_failure", "Hardware Failure Risk"
    CUSTOMER_EXPERIENCE = "customer_experience", "Customer Experience"


class RFEventType(models.TextChoices):
    INTERFERENCE = "interference", "Interference"
    HIDDEN_NODE = "hidden_node", "Hidden Node"
    ANOMALY = "anomaly", "Anomaly"


class Severity(models.TextChoices):
    LOW = "low", "Low"
    MEDIUM = "medium", "Medium"
    HIGH = "high", "High"
    CRITICAL = "critical", "Critical"


class HealthScore(models.Model):
    device = models.ForeignKey("devices.Device", on_delete=models.CASCADE, related_name="health_scores")
    score = models.FloatField(help_text="0-100, higher is healthier")
    confidence = models.FloatField(help_text="0-1, based on how much recent data was available")
    factors = models.JSONField(default=dict, blank=True, help_text="Per-metric contribution breakdown")
    computed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-computed_at"]
        indexes = [models.Index(fields=["device", "-computed_at"])]

    def __str__(self):
        return f"HealthScore(device={self.device_id}) = {self.score:.1f} @ {self.computed_at:%Y-%m-%d %H:%M}"


class AIPrediction(models.Model):
    device = models.ForeignKey(
        "devices.Device", on_delete=models.CASCADE, null=True, blank=True, related_name="ai_predictions"
    )
    sector = models.ForeignKey(
        "towers.Sector", on_delete=models.CASCADE, null=True, blank=True, related_name="ai_predictions"
    )
    prediction_type = models.CharField(max_length=32, choices=PredictionType.choices)
    predicted_value = models.FloatField(null=True, blank=True)
    confidence_score = models.FloatField(help_text="0-1")
    horizon = models.CharField(max_length=32, blank=True, help_text="e.g. '24h', '7d'")
    model_version = models.CharField(
        max_length=64, help_text="e.g. 'heuristic-v1', 'linreg-v1' — what actually produced this value"
    )
    details = models.JSONField(default=dict, blank=True)
    computed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-computed_at"]
        indexes = [
            models.Index(fields=["prediction_type", "-computed_at"]),
            models.Index(fields=["device", "-computed_at"]),
            models.Index(fields=["sector", "-computed_at"]),
        ]

    def __str__(self):
        target = f"device={self.device_id}" if self.device_id else f"sector={self.sector_id}"
        return f"AIPrediction({self.prediction_type}, {target}) @ {self.computed_at:%Y-%m-%d %H:%M}"


class RFEvent(models.Model):
    device = models.ForeignKey(
        "devices.Device", on_delete=models.CASCADE, null=True, blank=True, related_name="rf_events"
    )
    sector = models.ForeignKey(
        "towers.Sector", on_delete=models.CASCADE, null=True, blank=True, related_name="rf_events"
    )
    event_type = models.CharField(max_length=20, choices=RFEventType.choices)
    severity = models.CharField(max_length=10, choices=Severity.choices, default=Severity.MEDIUM)
    confidence = models.FloatField(help_text="0-1")
    details = models.JSONField(default=dict, blank=True)
    detected_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-detected_at"]
        indexes = [
            models.Index(fields=["event_type", "-detected_at"]),
            models.Index(fields=["device", "-detected_at"]),
            models.Index(fields=["sector", "-detected_at"]),
        ]

    def __str__(self):
        return f"RFEvent({self.event_type}, severity={self.severity}) @ {self.detected_at:%Y-%m-%d %H:%M}"

    @property
    def is_resolved(self) -> bool:
        return self.resolved_at is not None
