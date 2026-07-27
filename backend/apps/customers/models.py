from django.contrib.gis.db import models as gis_models
from django.db import models


class SubscriberStatus(models.TextChoices):
    ACTIVE = "active", "Active"
    SUSPENDED = "suspended", "Suspended"
    CANCELLED = "cancelled", "Cancelled"
    PENDING_INSTALL = "pending_install", "Pending Install"


class Subscriber(models.Model):
    account_number = models.CharField(max_length=32, unique=True)
    full_name = models.CharField(max_length=200)
    email = models.EmailField(blank=True)
    phone_number = models.CharField(max_length=32, blank=True)
    service_address = models.CharField(max_length=255, blank=True)
    location = gis_models.PointField(geography=True, null=True, blank=True)
    sector = models.ForeignKey(
        "towers.Sector", on_delete=models.SET_NULL, null=True, blank=True, related_name="subscribers"
    )
    device = models.ForeignKey(
        "devices.Device", on_delete=models.SET_NULL, null=True, blank=True, related_name="subscribers"
    )
    plan_name = models.CharField(max_length=100, blank=True)
    status = models.CharField(max_length=20, choices=SubscriberStatus.choices, default=SubscriberStatus.ACTIVE)
    installed_at = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["full_name"]
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["account_number"]),
        ]

    def __str__(self):
        return f"{self.account_number} — {self.full_name}"
