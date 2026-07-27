"""Creates a `Notification` for every active user in the given roles,
then delivers each one live (WebSocket, per-user Channels group) and by
email (best-effort, via Celery). Called from `apps.notifications.signals`
— the apps that actually generate RF events/predictions/recommendations/
jobs never need to know notifications exist.
"""

from __future__ import annotations

import logging

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.contrib.auth import get_user_model

from apps.notifications.models import Notification, NotificationSeverity

logger = logging.getLogger(__name__)


def notify_roles(
    roles: list[str],
    *,
    notification_type: str,
    title: str,
    message: str,
    severity: str = NotificationSeverity.INFO,
    resource_type: str = "",
    resource_id: str = "",
) -> list[Notification]:
    user_model = get_user_model()
    recipients = user_model.objects.filter(role__in=roles, is_active=True)

    created = []
    for recipient in recipients:
        notification = Notification.objects.create(
            recipient=recipient,
            notification_type=notification_type,
            severity=severity,
            title=title,
            message=message,
            resource_type=resource_type,
            resource_id=str(resource_id),
        )
        _broadcast(notification)
        _send_email(notification)
        created.append(notification)

    return created


def _broadcast(notification: Notification) -> None:
    channel_layer = get_channel_layer()
    if channel_layer is None:
        return
    payload = {
        "type": "notification.message",
        "id": notification.pk,
        "notification_type": notification.notification_type,
        "severity": notification.severity,
        "title": notification.title,
        "message": notification.message,
        "resource_type": notification.resource_type,
        "resource_id": notification.resource_id,
        "created_at": notification.created_at.isoformat(),
    }
    try:
        async_to_sync(channel_layer.group_send)(f"notifications.user.{notification.recipient_id}", payload)
    except Exception:
        logger.exception("Failed to broadcast notification %s", notification.pk)


def _send_email(notification: Notification) -> None:
    from apps.notifications.tasks import send_notification_email_task

    send_notification_email_task.delay(notification.pk)
