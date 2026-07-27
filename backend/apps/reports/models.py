from django.conf import settings
from django.db import models


class ReportType(models.TextChoices):
    NETWORK_HEALTH = "network_health", "Network Health"
    CAPACITY_PLANNING = "capacity_planning", "Capacity Planning"
    OPTIMIZATION_ACTIVITY = "optimization_activity", "Optimization Activity"
    CUSTOMER_EXPERIENCE = "customer_experience", "Customer Experience"


class ReportStatus(models.TextChoices):
    PENDING = "pending", "Pending"
    COMPLETED = "completed", "Completed"
    FAILED = "failed", "Failed"


class Report(models.Model):
    """A generated operational report over `[period_start, period_end)`.
    `data` always carries a `rows` key (flat list of dicts, for the CSV
    export) and a `summary` key (for the JSON view) regardless of
    `report_type`, so every generator flattens the same way.
    """

    report_type = models.CharField(max_length=32, choices=ReportType.choices)
    status = models.CharField(max_length=15, choices=ReportStatus.choices, default=ReportStatus.PENDING)
    period_start = models.DateTimeField()
    period_end = models.DateTimeField()
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    data = models.JSONField(default=dict, blank=True)
    narrative = models.TextField(
        blank=True, help_text="LLM-generated executive-summary prose (apps.reports.services.narrative). Empty if unconfigured or generation failed."
    )
    error = models.TextField(blank=True)
    generated_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["report_type", "-created_at"]),
            models.Index(fields=["status"]),
        ]

    def __str__(self):
        return f"Report({self.report_type}, {self.status}) @ {self.created_at:%Y-%m-%d %H:%M}"
