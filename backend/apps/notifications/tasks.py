import logging

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail

from apps.notifications.models import Notification

logger = logging.getLogger(__name__)


@shared_task
def send_notification_email_task(notification_id: int) -> None:
    """Best-effort email delivery — a failure here is logged, never
    raised, since it shouldn't invalidate the notification record itself
    (the in-app/WebSocket delivery already happened by the time this
    runs).
    """
    try:
        notification = Notification.objects.select_related("recipient").get(pk=notification_id)
    except Notification.DoesNotExist:
        logger.warning("send_notification_email_task: notification %s no longer exists", notification_id)
        return

    if not notification.recipient.email:
        return

    try:
        send_mail(
            subject=f"[AWNOS] {notification.title}",
            message=notification.message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[notification.recipient.email],
            fail_silently=False,
        )
    except Exception:
        logger.exception("Failed to email notification %s to %s", notification.pk, notification.recipient.email)
