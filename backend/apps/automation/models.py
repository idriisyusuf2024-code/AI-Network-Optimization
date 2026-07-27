from django.conf import settings
from django.db import models


class ExecutionMode(models.TextChoices):
    MANUAL = "manual", "Manual"
    SCHEDULED = "scheduled", "Scheduled"
    AUTOMATIC = "automatic", "Automatic"


class JobStatus(models.TextChoices):
    PENDING_APPROVAL = "pending_approval", "Pending Approval"
    APPROVED = "approved", "Approved"
    SCHEDULED = "scheduled", "Scheduled"
    RUNNING = "running", "Running"
    SUCCEEDED = "succeeded", "Succeeded"
    FAILED = "failed", "Failed"
    ROLLED_BACK = "rolled_back", "Rolled Back"
    CANCELLED = "cancelled", "Cancelled"


class AutomationJob(models.Model):
    """One execution attempt of an approved `OptimizationRecommendation`.
    This table *is* the execution history the spec asks for — every
    status transition happens on the same row, and rollbacks are new jobs
    linked back via `rollback_of` rather than mutating history away.
    """

    recommendation = models.ForeignKey(
        "optimization.OptimizationRecommendation", on_delete=models.PROTECT, related_name="automation_jobs"
    )
    execution_mode = models.CharField(max_length=15, choices=ExecutionMode.choices, default=ExecutionMode.MANUAL)
    status = models.CharField(max_length=20, choices=JobStatus.choices, default=JobStatus.PENDING_APPROVAL)
    dry_run = models.BooleanField(
        default=True, help_text="Safety default — a real device push requires an explicit, deliberate opt-out."
    )
    scheduled_for = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    executed_at = models.DateTimeField(null=True, blank=True)
    result = models.JSONField(default=dict, blank=True, help_text="Commands sent/planned, verification outcome, errors")
    rollback_of = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="rollback_jobs"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["execution_mode"]),
            models.Index(fields=["scheduled_for"]),
        ]

    def __str__(self):
        return f"AutomationJob(recommendation={self.recommendation_id}, {self.status})"
