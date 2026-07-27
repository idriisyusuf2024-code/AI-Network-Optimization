from django.conf import settings
from django.db import models


class NotificationType(models.TextChoices):
    RF_EVENT = "rf_event", "RF Event"
    HARDWARE_RISK = "hardware_risk", "Hardware Risk"
    RECOMMENDATION_PENDING = "recommendation_pending", "Recommendation Pending"
    JOB_PENDING_APPROVAL = "job_pending_approval", "Job Pending Approval"
    JOB_FAILED = "job_failed", "Job Failed"


class NotificationSeverity(models.TextChoices):
    INFO = "info", "Info"
    WARNING = "warning", "Warning"
    CRITICAL = "critical", "Critical"


class Notification(models.Model):
    """A single in-app + emailed alert. Created by `apps.notifications
    .signals` listening for `post_save` on models in other apps (RFEvent,
    high/critical-risk AIPrediction, pending OptimizationRecommendation,
    pending-approval/failed AutomationJob) without those apps needing to
    know notifications exist.
    """

    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    notification_type = models.CharField(max_length=32, choices=NotificationType.choices)
    severity = models.CharField(max_length=10, choices=NotificationSeverity.choices, default=NotificationSeverity.INFO)
    title = models.CharField(max_length=200)
    message = models.TextField()
    resource_type = models.CharField(max_length=64, blank=True)
    resource_id = models.CharField(max_length=64, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["recipient", "-created_at"]),
            models.Index(fields=["recipient", "is_read"]),
        ]

    def __str__(self):
        return f"Notification({self.notification_type}, recipient={self.recipient_id}) @ {self.created_at:%Y-%m-%d %H:%M}"
