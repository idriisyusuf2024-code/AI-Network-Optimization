from django.contrib.auth.models import AbstractUser
from django.db import models


class RoleChoices(models.TextChoices):
    SUPER_ADMIN = "super_admin", "Super Admin"
    ADMINISTRATOR = "administrator", "Administrator"
    NOC_ENGINEER = "noc_engineer", "NOC Engineer"
    RF_ENGINEER = "rf_engineer", "RF Engineer"
    OPERATIONS = "operations", "Operations"
    READ_ONLY = "read_only", "Read Only"
    EXECUTIVE = "executive", "Executive"


class User(AbstractUser):
    """Custom user model. Authorization is primarily driven by `role`
    (fast, no-join checks in DRF permission classes); each role is also
    mirrored to a Django Group of the same name (see signals.py) so
    fine-grained, admin-configurable per-model permissions can still be
    layered on top via the standard auth Group/Permission tables.
    """

    email = models.EmailField(unique=True)
    role = models.CharField(max_length=32, choices=RoleChoices.choices, default=RoleChoices.READ_ONLY)
    phone_number = models.CharField(max_length=32, blank=True)
    is_mfa_required = models.BooleanField(
        default=False,
        help_text="If set, this account cannot obtain a JWT without a verified MFA code.",
    )

    REQUIRED_FIELDS = ["email"]

    class Meta:
        ordering = ["username"]
        indexes = [models.Index(fields=["role"])]

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"


class LoginHistory(models.Model):
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="login_history", null=True, blank=True
    )
    username_attempted = models.CharField(max_length=150)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=512, blank=True)
    was_successful = models.BooleanField()
    failure_reason = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "login history"
        indexes = [
            models.Index(fields=["user", "-created_at"]),
            models.Index(fields=["-created_at"]),
        ]

    def __str__(self):
        status = "success" if self.was_successful else "failure"
        return f"{self.username_attempted} @ {self.created_at:%Y-%m-%d %H:%M} ({status})"


class UserSession(models.Model):
    """Tracks issued refresh tokens so users/admins can view and revoke
    active sessions. `refresh_token_jti` links back to simplejwt's
    OutstandingToken so revocation can blacklist the real token.
    """

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="sessions")
    refresh_token_jti = models.CharField(max_length=64, unique=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=512, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_seen_at = models.DateTimeField(auto_now=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "-created_at"])]

    def __str__(self):
        return f"session {self.refresh_token_jti[:8]} for {self.user.username}"

    @property
    def is_active(self) -> bool:
        return self.revoked_at is None
