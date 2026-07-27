"""post_save receivers that turn events in other apps into notifications,
without those apps needing to import or know about apps.notifications.
Wired via `apps.notifications.apps.NotificationsConfig.ready()`.
"""

from __future__ import annotations

from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.accounts.models import RoleChoices
from apps.analytics.models import AIPrediction, PredictionType, RFEvent
from apps.automation.models import AutomationJob, JobStatus
from apps.notifications.models import NotificationSeverity, NotificationType
from apps.notifications.services import notify_roles
from apps.optimization.models import OptimizationRecommendation, RecommendationStatus

_RF_EVENT_SEVERITY_TO_NOTIFICATION_SEVERITY = {
    "low": NotificationSeverity.INFO,
    "medium": NotificationSeverity.INFO,
    "high": NotificationSeverity.WARNING,
    "critical": NotificationSeverity.CRITICAL,
}


@receiver(post_save, sender=RFEvent)
def on_rf_event_created(sender, instance: RFEvent, created: bool, **kwargs) -> None:
    if not created:
        return
    target = f"device {instance.device_id}" if instance.device_id else f"sector {instance.sector_id}"
    notify_roles(
        [RoleChoices.RF_ENGINEER, RoleChoices.NOC_ENGINEER],
        notification_type=NotificationType.RF_EVENT,
        title=f"{instance.get_event_type_display()} detected",
        message=f"{instance.get_event_type_display()} ({instance.severity}) detected on {target}.",
        severity=_RF_EVENT_SEVERITY_TO_NOTIFICATION_SEVERITY.get(instance.severity, NotificationSeverity.INFO),
        resource_type="RFEvent",
        resource_id=instance.pk,
    )


@receiver(post_save, sender=AIPrediction)
def on_hardware_risk_prediction_created(sender, instance: AIPrediction, created: bool, **kwargs) -> None:
    if not created or instance.prediction_type != PredictionType.HARDWARE_FAILURE:
        return
    risk_level = instance.details.get("risk_level")
    if risk_level not in ("high", "critical"):
        return
    notify_roles(
        [RoleChoices.RF_ENGINEER, RoleChoices.NOC_ENGINEER, RoleChoices.OPERATIONS],
        notification_type=NotificationType.HARDWARE_RISK,
        title=f"Device {instance.device_id} hardware risk: {risk_level}",
        message=f"Device {instance.device_id} hardware failure risk score is {instance.predicted_value} ({risk_level}).",
        severity=NotificationSeverity.CRITICAL if risk_level == "critical" else NotificationSeverity.WARNING,
        resource_type="AIPrediction",
        resource_id=instance.pk,
    )


@receiver(post_save, sender=OptimizationRecommendation)
def on_recommendation_created(sender, instance: OptimizationRecommendation, created: bool, **kwargs) -> None:
    if not created or instance.status != RecommendationStatus.PENDING:
        return
    notify_roles(
        [RoleChoices.RF_ENGINEER],
        notification_type=NotificationType.RECOMMENDATION_PENDING,
        title=f"New {instance.get_recommendation_type_display()} recommendation pending review",
        message=(
            f"Sector {instance.sector_id}: {instance.get_recommendation_type_display()} recommendation "
            f"(risk={instance.risk_level}) is awaiting approval."
        ),
        severity=NotificationSeverity.INFO,
        resource_type="OptimizationRecommendation",
        resource_id=instance.pk,
    )


@receiver(post_save, sender=AutomationJob)
def on_automation_job_saved(sender, instance: AutomationJob, created: bool, **kwargs) -> None:
    """Jobs are terminal once failed (no in-place retry), so the `FAILED`
    branch fires exactly once per real failure, not repeatedly.
    """
    if created and instance.status == JobStatus.PENDING_APPROVAL:
        notify_roles(
            [RoleChoices.RF_ENGINEER],
            notification_type=NotificationType.JOB_PENDING_APPROVAL,
            title="Automation job awaiting approval",
            message=f"Job {instance.pk} (recommendation {instance.recommendation_id}) is awaiting approval.",
            severity=NotificationSeverity.INFO,
            resource_type="AutomationJob",
            resource_id=instance.pk,
        )
    elif not created and instance.status == JobStatus.FAILED:
        notify_roles(
            [RoleChoices.RF_ENGINEER, RoleChoices.NOC_ENGINEER],
            notification_type=NotificationType.JOB_FAILED,
            title="Automation job failed",
            message=f"Job {instance.pk} (recommendation {instance.recommendation_id}) failed and may need rollback.",
            severity=NotificationSeverity.CRITICAL,
            resource_type="AutomationJob",
            resource_id=instance.pk,
        )
