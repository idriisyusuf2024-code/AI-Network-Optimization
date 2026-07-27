import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.models import RoleChoices
from apps.accounts.tests.factories import UserFactory
from apps.notifications import services
from apps.notifications.models import Notification, NotificationType

pytestmark = pytest.mark.django_db


def _authed_client(username, role, password="S3curePassw0rd!"):
    user = UserFactory(username=username, password=password, role=role)
    client = APIClient()
    tokens = client.post(reverse("token-obtain"), {"username": username, "password": password}, format="json").data
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    return client, user


@pytest.fixture(autouse=True)
def _no_side_effects(monkeypatch):
    monkeypatch.setattr(services, "_broadcast", lambda notification: None)
    monkeypatch.setattr(services, "_send_email", lambda notification: None)


def test_user_only_sees_own_notifications():
    client, user = _authed_client("me", RoleChoices.RF_ENGINEER)
    services.notify_roles([RoleChoices.RF_ENGINEER], notification_type=NotificationType.RF_EVENT, title="t", message="m")
    UserFactory(username="other", role=RoleChoices.RF_ENGINEER)
    services.notify_roles([RoleChoices.RF_ENGINEER], notification_type=NotificationType.RF_EVENT, title="t2", message="m2")

    response = client.get(reverse("notification-list"))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["count"] == Notification.objects.filter(recipient=user).count()
    assert all(n["title"] in ("t", "t2") for n in response.data["results"])


def test_mark_read():
    client, user = _authed_client("reader", RoleChoices.NOC_ENGINEER)
    services.notify_roles([RoleChoices.NOC_ENGINEER], notification_type=NotificationType.JOB_FAILED, title="t", message="m")
    notification = Notification.objects.get(recipient=user)

    response = client.patch(reverse("notification-mark-read", args=[notification.pk]))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["is_read"] is True
    notification.refresh_from_db()
    assert notification.is_read is True


def test_cannot_mark_read_another_users_notification():
    client, _user = _authed_client("nosy", RoleChoices.NOC_ENGINEER)
    other = UserFactory(username="victim", role=RoleChoices.NOC_ENGINEER)
    services.notify_roles([RoleChoices.NOC_ENGINEER], notification_type=NotificationType.JOB_FAILED, title="t", message="m")
    others_notification = Notification.objects.get(recipient=other)

    response = client.patch(reverse("notification-mark-read", args=[others_notification.pk]))

    assert response.status_code == status.HTTP_404_NOT_FOUND


def test_mark_all_read():
    client, user = _authed_client("bulkreader", RoleChoices.RF_ENGINEER)
    services.notify_roles([RoleChoices.RF_ENGINEER], notification_type=NotificationType.RF_EVENT, title="t1", message="m")
    services.notify_roles([RoleChoices.RF_ENGINEER], notification_type=NotificationType.RF_EVENT, title="t2", message="m")

    response = client.post(reverse("notification-mark-all-read"))

    assert response.status_code == status.HTTP_200_OK
    assert response.data["marked_read"] == 2
    assert Notification.objects.filter(recipient=user, is_read=False).count() == 0


def test_filter_by_is_read():
    client, user = _authed_client("filterer", RoleChoices.RF_ENGINEER)
    services.notify_roles([RoleChoices.RF_ENGINEER], notification_type=NotificationType.RF_EVENT, title="unread", message="m")
    Notification.objects.filter(recipient=user).update(is_read=False)

    response = client.get(reverse("notification-list"), {"is_read": "false"})

    assert response.status_code == status.HTTP_200_OK
    assert response.data["count"] == 1
