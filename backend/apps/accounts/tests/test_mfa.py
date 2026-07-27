import pyotp
import pytest
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.services import MFAService
from apps.accounts.tests.factories import UserFactory

pytestmark = pytest.mark.django_db


def _authed_client(user, password="S3curePassw0rd!"):
    client = APIClient()
    tokens = client.post(
        reverse("token-obtain"), {"username": user.username, "password": password}, format="json"
    ).data
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
    return client


def test_mfa_setup_and_verify_enables_mfa():
    user = UserFactory(username="erin", password="S3curePassw0rd!")
    client = _authed_client(user)

    setup_response = client.post(reverse("mfa-setup"))
    assert setup_response.status_code == status.HTTP_200_OK
    assert "otpauth_url" in setup_response.data

    secret = pyotp.parse_uri(setup_response.data["otpauth_url"]).secret
    valid_code = pyotp.TOTP(secret).now()

    verify_response = client.post(reverse("mfa-verify"), {"token": valid_code}, format="json")
    assert verify_response.status_code == status.HTTP_200_OK
    assert MFAService.is_mfa_enabled(user)


def test_login_requires_otp_once_mfa_enabled():
    import time

    user = UserFactory(username="frank", password="S3curePassw0rd!")
    client = _authed_client(user)
    setup_response = client.post(reverse("mfa-setup"))
    secret = pyotp.parse_uri(setup_response.data["otpauth_url"]).secret
    totp = pyotp.TOTP(secret)
    now = int(time.time())
    # django-otp's replay protection is monotonic: once a time-step has been
    # verified, only a *later* step will verify again. Consume the previous
    # step for mfa-verify (still inside the default +/-1 step drift
    # tolerance) so the login attempt below can use the current step.
    client.post(reverse("mfa-verify"), {"token": totp.at(now - 30)}, format="json")

    anon_client = APIClient()
    no_otp_response = anon_client.post(
        reverse("token-obtain"), {"username": "frank", "password": "S3curePassw0rd!"}, format="json"
    )
    assert no_otp_response.status_code == status.HTTP_400_BAD_REQUEST

    with_otp_response = anon_client.post(
        reverse("token-obtain"),
        {"username": "frank", "password": "S3curePassw0rd!", "otp_token": totp.at(now)},
        format="json",
    )
    assert with_otp_response.status_code == status.HTTP_200_OK


def test_mfa_disable_removes_requirement():
    user = UserFactory(username="grace", password="S3curePassw0rd!")
    client = _authed_client(user)
    setup_response = client.post(reverse("mfa-setup"))
    secret = pyotp.parse_uri(setup_response.data["otpauth_url"]).secret
    client.post(reverse("mfa-verify"), {"token": pyotp.TOTP(secret).now()}, format="json")

    disable_response = client.post(reverse("mfa-disable"))

    assert disable_response.status_code == status.HTTP_200_OK
    assert not MFAService.is_mfa_enabled(user)
