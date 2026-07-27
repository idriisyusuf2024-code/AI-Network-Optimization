import pytest

from apps.accounts.models import RoleChoices
from apps.accounts.tests.factories import UserFactory
from apps.notifications import services
from apps.notifications.models import Notification, NotificationSeverity, NotificationType

pytestmark = pytest.mark.django_db


def test_notify_roles_creates_one_notification_per_matching_active_user(monkeypatch):
    monkeypatch.setattr(services, "_broadcast", lambda notification: None)
    monkeypatch.setattr(services, "_send_email", lambda notification: None)

    rf_engineer = UserFactory(role=RoleChoices.RF_ENGINEER)
    UserFactory(role=RoleChoices.NOC_ENGINEER)
    UserFactory(role=RoleChoices.READ_ONLY)

    created = services.notify_roles(
        [RoleChoices.RF_ENGINEER],
        notification_type=NotificationType.RECOMMENDATION_PENDING,
        title="Test",
        message="Test message",
    )

    assert len(created) == 1
    assert created[0].recipient_id == rf_engineer.pk
    assert Notification.objects.count() == 1


def test_notify_roles_skips_inactive_users(monkeypatch):
    monkeypatch.setattr(services, "_broadcast", lambda notification: None)
    monkeypatch.setattr(services, "_send_email", lambda notification: None)

    UserFactory(role=RoleChoices.RF_ENGINEER, is_active=False)

    created = services.notify_roles(
        [RoleChoices.RF_ENGINEER],
        notification_type=NotificationType.RECOMMENDATION_PENDING,
        title="Test",
        message="Test message",
    )

    assert created == []


def test_notify_roles_sets_severity_and_resource_fields(monkeypatch):
    monkeypatch.setattr(services, "_broadcast", lambda notification: None)
    monkeypatch.setattr(services, "_send_email", lambda notification: None)
    UserFactory(role=RoleChoices.NOC_ENGINEER)

    created = services.notify_roles(
        [RoleChoices.NOC_ENGINEER],
        notification_type=NotificationType.JOB_FAILED,
        title="Job failed",
        message="details",
        severity=NotificationSeverity.CRITICAL,
        resource_type="AutomationJob",
        resource_id=42,
    )

    assert created[0].severity == NotificationSeverity.CRITICAL
    assert created[0].resource_type == "AutomationJob"
    assert created[0].resource_id == "42"


def test_notify_roles_triggers_broadcast_and_email(monkeypatch):
    broadcast_calls = []
    email_calls = []
    monkeypatch.setattr(services, "_broadcast", lambda notification: broadcast_calls.append(notification.pk))
    monkeypatch.setattr(services, "_send_email", lambda notification: email_calls.append(notification.pk))
    UserFactory(role=RoleChoices.RF_ENGINEER)

    created = services.notify_roles(
        [RoleChoices.RF_ENGINEER], notification_type=NotificationType.RF_EVENT, title="t", message="m"
    )

    assert broadcast_calls == [created[0].pk]
    assert email_calls == [created[0].pk]
