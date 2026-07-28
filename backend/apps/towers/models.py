from django.contrib.gis.db import models as gis_models
from django.core.validators import MaxValueValidator
from django.db import models

from apps.towers.fields import EncryptedCharField


class SiteStatus(models.TextChoices):
    ACTIVE = "active", "Active"
    MAINTENANCE = "maintenance", "Maintenance"
    OFFLINE = "offline", "Offline"
    DECOMMISSIONED = "decommissioned", "Decommissioned"


class FrequencyBand(models.TextChoices):
    UNKNOWN = "unknown", "Unknown"
    BAND_900MHZ = "900mhz", "900 MHz"
    BAND_2_4GHZ = "2_4ghz", "2.4 GHz"
    BAND_3GHZ = "3ghz", "3 GHz"
    BAND_5GHZ = "5ghz", "5 GHz"
    BAND_6GHZ = "6ghz", "6 GHz"
    BAND_11GHZ = "11ghz", "11 GHz (airFiber)"
    BAND_24GHZ = "24ghz", "24 GHz (airFiber)"


class TowerSite(models.Model):
    name = models.CharField(max_length=150, unique=True)
    code = models.CharField(max_length=32, unique=True, help_text="Short internal site code, e.g. TWR-014")
    location = gis_models.PointField(
        geography=True,
        null=True,
        blank=True,
        help_text="WGS84 latitude/longitude. Nullable because a site auto-imported from "
        "AirControl may not report coordinates until someone fills them in.",
    )
    elevation_meters = models.FloatField(null=True, blank=True)
    address = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=20, choices=SiteStatus.choices, default=SiteStatus.ACTIVE)
    external_aircontrol_id = models.CharField(max_length=100, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        indexes = [models.Index(fields=["status"])]

    def __str__(self):
        return f"{self.code} — {self.name}"


class Sector(models.Model):
    tower_site = models.ForeignKey(TowerSite, on_delete=models.CASCADE, related_name="sectors")
    name = models.CharField(max_length=150)
    azimuth_degrees = models.PositiveSmallIntegerField(
        validators=[MaxValueValidator(359)], help_text="Compass bearing, 0-359"
    )
    beamwidth_degrees = models.PositiveSmallIntegerField(default=90)
    frequency_band = models.CharField(max_length=20, choices=FrequencyBand.choices)
    center_frequency_mhz = models.PositiveIntegerField(null=True, blank=True)
    channel_width_mhz = models.PositiveIntegerField(
        null=True, blank=True, help_text="e.g. 20/40 for AirMax radios; needed before the RF Twin can simulate this sector."
    )
    tx_power_dbm = models.FloatField(
        null=True, blank=True, help_text="Transmit power in dBm; needed before the RF Twin can simulate this sector."
    )
    antenna_gain_dbi = models.FloatField(
        null=True,
        blank=True,
        help_text="Sector antenna gain in dBi (typical AirMax sector antennas: 16-21); "
        "needed before the RF Twin can simulate this sector.",
    )
    status = models.CharField(max_length=20, choices=SiteStatus.choices, default=SiteStatus.ACTIVE)
    external_aircontrol_id = models.CharField(max_length=100, blank=True, db_index=True)
    ssh_username = EncryptedCharField(
        blank=True,
        help_text="Overrides SSH_DEFAULT_USERNAME for this sector's devices only — leave blank to use the "
        "fleet-wide default. Encrypted at rest.",
    )
    ssh_password = EncryptedCharField(
        blank=True,
        help_text="Overrides SSH_DEFAULT_PASSWORD for this sector's devices only — leave blank to use the "
        "fleet-wide default. Encrypted at rest.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["tower_site__name", "name"]
        constraints = [
            models.UniqueConstraint(fields=["tower_site", "name"], name="unique_sector_name_per_site")
        ]
        indexes = [
            models.Index(fields=["status"]),
            models.Index(fields=["frequency_band"]),
        ]

    def __str__(self):
        return f"{self.tower_site.code}/{self.name}"
