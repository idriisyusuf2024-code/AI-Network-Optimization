from django.contrib.gis.db import models as gis_models
from django.db import models


class DeviceHardwareModel(models.TextChoices):
    ROCKET_PRISM_5AC = "rocket_prism_5ac", "Rocket Prism 5AC"
    ROCKET_M5 = "rocket_m5", "Rocket M5"
    ROCKET_M3 = "rocket_m3", "Rocket M3"
    LITEBEAM = "litebeam", "LiteBeam"
    NANOBEAM = "nanobeam", "NanoBeam"
    POWERBEAM = "powerbeam", "PowerBeam"
    AIRFIBER = "airfiber", "airFiber"
    EDGESWITCH = "edgeswitch", "EdgeSwitch"
    OTHER = "other", "Other"


class DeviceRole(models.TextChoices):
    ACCESS_POINT = "access_point", "Access Point"
    STATION = "station", "Station / CPE"
    BACKHAUL = "backhaul", "Backhaul"
    SWITCH = "switch", "Switch"


class DeviceStatus(models.TextChoices):
    ONLINE = "online", "Online"
    OFFLINE = "offline", "Offline"
    UNKNOWN = "unknown", "Unknown"
    DECOMMISSIONED = "decommissioned", "Decommissioned"


class Device(models.Model):
    sector = models.ForeignKey(
        "towers.Sector", on_delete=models.SET_NULL, null=True, blank=True, related_name="devices"
    )
    name = models.CharField(max_length=150)
    hardware_model = models.CharField(
        max_length=32, choices=DeviceHardwareModel.choices, default=DeviceHardwareModel.OTHER
    )
    role = models.CharField(max_length=20, choices=DeviceRole.choices, default=DeviceRole.ACCESS_POINT)
    mac_address = models.CharField(max_length=17, unique=True, null=True, blank=True, db_index=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    location = gis_models.PointField(geography=True, null=True, blank=True)
    firmware_version = models.CharField(max_length=64, blank=True)
    status = models.CharField(max_length=20, choices=DeviceStatus.choices, default=DeviceStatus.UNKNOWN)
    last_seen_at = models.DateTimeField(null=True, blank=True)
    external_aircontrol_id = models.CharField(max_length=100, blank=True, db_index=True)
    raw_aircontrol_payload = models.JSONField(
        default=dict, blank=True, help_text="Last raw payload received from AirControl, kept for traceability."
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["hardware_model"]),
            models.Index(fields=["external_aircontrol_id"]),
        ]

    def __str__(self):
        return f"{self.name} ({self.get_hardware_model_display()})"
