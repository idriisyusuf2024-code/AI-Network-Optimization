from __future__ import annotations

import base64
import logging
from io import BytesIO

import qrcode
from django.conf import settings
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.core.mail import send_mail
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from django_otp.plugins.otp_totp.models import TOTPDevice
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.models import LoginHistory, User, UserSession
from apps.audit.services import get_client_ip, log_action

logger = logging.getLogger(__name__)

_password_reset_token_generator = PasswordResetTokenGenerator()


class MFAService:
    """TOTP-based MFA on top of django-otp."""

    @staticmethod
    def is_mfa_enabled(user: User) -> bool:
        return TOTPDevice.objects.filter(user=user, confirmed=True).exists()

    @staticmethod
    def verify_token(user: User, token: str) -> bool:
        device = TOTPDevice.objects.filter(user=user, confirmed=True).first()
        return bool(device and device.verify_token(token))

    @staticmethod
    def begin_setup(user: User) -> dict:
        # Remove any unconfirmed device left over from a previous, abandoned attempt.
        TOTPDevice.objects.filter(user=user, confirmed=False).delete()
        device = TOTPDevice.objects.create(user=user, name=f"{user.username}-totp", confirmed=False)

        otpauth_url = device.config_url
        qr_img = qrcode.make(otpauth_url)
        buffer = BytesIO()
        qr_img.save(buffer, format="PNG")
        qr_base64 = base64.b64encode(buffer.getvalue()).decode("ascii")

        return {"otpauth_url": otpauth_url, "qr_code_base64": qr_base64}

    @staticmethod
    def confirm_setup(user: User, token: str) -> bool:
        device = TOTPDevice.objects.filter(user=user, confirmed=False).first()
        if not device or not device.verify_token(token):
            return False
        device.confirmed = True
        device.save(update_fields=["confirmed"])
        return True

    @staticmethod
    def disable(user: User) -> None:
        TOTPDevice.objects.filter(user=user).delete()


class AuthService:
    @staticmethod
    def record_login_attempt(request, username_attempted: str, *, user=None, success: bool, reason: str = ""):
        LoginHistory.objects.create(
            user=user,
            username_attempted=username_attempted,
            ip_address=get_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", "")[:512],
            was_successful=success,
            failure_reason=reason,
        )

    @staticmethod
    def issue_tokens(user: User, request) -> dict:
        refresh = RefreshToken.for_user(user)
        UserSession.objects.create(
            user=user,
            refresh_token_jti=refresh["jti"],
            ip_address=get_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", "")[:512],
        )
        AuthService.record_login_attempt(request, user.username, user=user, success=True)
        log_action(
            actor=user,
            action="auth.login",
            resource_type="User",
            resource_id=str(user.pk),
            request=request,
        )
        return {"access": str(refresh.access_token), "refresh": str(refresh)}

    @staticmethod
    def revoke_session(session: UserSession, *, actor=None, request=None) -> None:
        from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

        try:
            outstanding = OutstandingToken.objects.get(jti=session.refresh_token_jti)
            BlacklistedToken.objects.get_or_create(token=outstanding)
        except OutstandingToken.DoesNotExist:
            logger.warning("No OutstandingToken found for session %s during revoke", session.pk)

        session.revoked_at = timezone.now()
        session.save(update_fields=["revoked_at"])

        log_action(
            actor=actor or session.user,
            action="auth.session_revoked",
            resource_type="UserSession",
            resource_id=str(session.pk),
            request=request,
        )


class PasswordResetService:
    @staticmethod
    def request_reset(email: str) -> None:
        user = User.objects.filter(email__iexact=email, is_active=True).first()
        if not user:
            # Do not reveal whether the address is registered.
            return

        uid = urlsafe_base64_encode(force_bytes(user.pk))
        token = _password_reset_token_generator.make_token(user)
        reset_url = f"{settings.FRONTEND_URL}/reset-password/{uid}/{token}/"

        send_mail(
            subject="AWNOS password reset",
            message=(
                f"A password reset was requested for your AWNOS account.\n\n"
                f"Reset your password: {reset_url}\n\n"
                f"If you did not request this, you can safely ignore this email."
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
        )

    @staticmethod
    def confirm_reset(uidb64: str, token: str, new_password: str) -> bool:
        try:
            uid = urlsafe_base64_decode(uidb64).decode()
            user = User.objects.get(pk=uid)
        except (User.DoesNotExist, ValueError, TypeError, OverflowError):
            return False

        if not _password_reset_token_generator.check_token(user, token):
            return False

        user.set_password(new_password)
        user.save(update_fields=["password"])
        log_action(actor=user, action="auth.password_reset", resource_type="User", resource_id=str(user.pk))
        return True
