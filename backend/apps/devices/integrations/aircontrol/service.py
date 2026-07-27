from __future__ import annotations

import logging

from django.contrib.gis.geos import Point

from apps.devices.integrations.aircontrol.client import AirControlClient
from apps.devices.integrations.aircontrol.exceptions import AirControlError
from apps.devices.models import Device, DeviceHardwareModel, DeviceStatus
from apps.towers.models import FrequencyBand, Sector, SiteStatus, TowerSite

logger = logging.getLogger(__name__)

_HARDWARE_MODEL_ALIASES = {
    "rocketprism5ac": DeviceHardwareModel.ROCKET_PRISM_5AC,
    "rocketm5": DeviceHardwareModel.ROCKET_M5,
    "rocketm3": DeviceHardwareModel.ROCKET_M3,
    "litebeam": DeviceHardwareModel.LITEBEAM,
    "nanobeam": DeviceHardwareModel.NANOBEAM,
    "powerbeam": DeviceHardwareModel.POWERBEAM,
    "airfiber": DeviceHardwareModel.AIRFIBER,
    "edgeswitch": DeviceHardwareModel.EDGESWITCH,
}

# AirControl's real field names for site coordinates and device->site
# linkage aren't confirmed yet (no live instance to test against). These
# lists are checked in order against the raw payload; add/reorder entries
# here once real API responses are available instead of hunting through
# the sync logic below.
_SITE_LATITUDE_KEYS = ("lat", "latitude")
_SITE_LONGITUDE_KEYS = ("lng", "lon", "longitude")

DEFAULT_SECTOR_NAME = "Default Sector (auto-created)"


def normalize_hardware_model(raw: str | None) -> str:
    if not raw:
        return DeviceHardwareModel.OTHER
    key = raw.strip().lower().replace("-", "").replace("_", "").replace(" ", "")
    return _HARDWARE_MODEL_ALIASES.get(key, DeviceHardwareModel.OTHER)


def _first_present(raw: dict, keys: tuple[str, ...]):
    for key in keys:
        if raw.get(key) is not None:
            return raw[key]
    return None


def _extract_point(raw: dict) -> Point | None:
    lat = _first_present(raw, _SITE_LATITUDE_KEYS)
    lng = _first_present(raw, _SITE_LONGITUDE_KEYS)
    if lat is None or lng is None:
        return None
    try:
        return Point(float(lng), float(lat))
    except (TypeError, ValueError):
        return None


def _extract_site_external_id(raw_device: dict) -> str:
    site = raw_device.get("site")
    if isinstance(site, dict):
        return str(site.get("id") or "").strip()
    return str(raw_device.get("site_id") or raw_device.get("siteId") or "").strip()


class AirControlSyncService:
    """Pulls inventory from AirControl and idempotently upserts it into
    `TowerSite`, `Sector`, and `Device`.

    AirControl only knows about *devices* and the *sites* they're grouped
    under — it has no concept of RF sectors (azimuth/beamwidth/frequency
    planning is knowledge that lives with the ISP's RF team, not the NMS).
    So every synced site gets one placeholder "default sector" that its
    devices attach to automatically; nothing is left unimported. Once the
    RF team defines the real, azimuth-differentiated sectors for a site
    (via the existing Sector API), devices can be reassigned to them —
    a one-time, ~1,000-row task instead of manually entering 11,000+
    devices.
    """

    def __init__(self, client: AirControlClient | None = None):
        self._client = client

    def sync(self, *, dry_run: bool = False) -> dict:
        client = self._client or AirControlClient()

        with client:
            raw_sites = self._safe_list_sites(client)
            raw_devices = client.list_devices()

        site_result = self._sync_sites(raw_sites, dry_run=dry_run)
        device_result = self._sync_devices(raw_devices, dry_run=dry_run)

        result = {"sites": site_result, "devices": device_result}
        logger.info("AirControl sync complete: %s", result)
        return result

    @staticmethod
    def _safe_list_sites(client: AirControlClient) -> list[dict]:
        """Sites are a best-effort addition on top of the confirmed device
        sync — if AirControl doesn't expose `/api/sites` (wrong path, older
        API version, etc.) devices still sync, just without tower linkage.
        """
        try:
            return client.list_sites()
        except AirControlError as exc:
            logger.warning("Skipping AirControl site sync (devices will still sync): %s", exc)
            return []

    def _sync_sites(self, raw_sites: list[dict], *, dry_run: bool) -> dict:
        created = updated = skipped = 0

        for raw in raw_sites:
            external_id = str(raw.get("id") or raw.get("site_id") or "").strip()
            if not external_id:
                skipped += 1
                continue

            lookup = {"external_aircontrol_id": external_id}
            defaults = {
                "name": raw.get("name") or raw.get("site_name") or f"AirControl Site {external_id}",
                "code": raw.get("code") or f"AC-{external_id}",
                "location": _extract_point(raw),
                "address": raw.get("address") or "",
            }

            if dry_run:
                exists = TowerSite.objects.filter(**lookup).exists()
                created += int(not exists)
                updated += int(exists)
                continue

            tower_site, was_created = TowerSite.objects.update_or_create(defaults=defaults, **lookup)
            self._ensure_default_sector(tower_site)
            created += int(was_created)
            updated += int(not was_created)

        return {"created": created, "updated": updated, "skipped": skipped, "total": len(raw_sites)}

    @staticmethod
    def _ensure_default_sector(tower_site: TowerSite) -> Sector:
        sector, _ = Sector.objects.get_or_create(
            tower_site=tower_site,
            name=DEFAULT_SECTOR_NAME,
            defaults={
                "azimuth_degrees": 0,
                "frequency_band": FrequencyBand.UNKNOWN,
                "status": SiteStatus.ACTIVE,
            },
        )
        return sector

    def _sync_devices(self, raw_devices: list[dict], *, dry_run: bool) -> dict:
        created = updated = skipped = 0

        for raw in raw_devices:
            external_id = str(raw.get("id") or raw.get("device_id") or "").strip()
            mac_address = (raw.get("mac") or raw.get("mac_address") or "").strip().upper() or None

            if not external_id and not mac_address:
                skipped += 1
                continue

            lookup = {"external_aircontrol_id": external_id} if external_id else {"mac_address": mac_address}

            defaults = {
                "name": raw.get("name") or raw.get("hostname") or external_id or mac_address,
                "hardware_model": normalize_hardware_model(raw.get("model") or raw.get("platform")),
                "ip_address": raw.get("ip") or raw.get("ip_address") or None,
                "firmware_version": raw.get("firmware") or raw.get("firmware_version") or "",
                "status": (
                    DeviceStatus.ONLINE
                    if raw.get("status") in ("online", "up", True)
                    else DeviceStatus.OFFLINE
                ),
                "raw_aircontrol_payload": raw,
            }
            if external_id:
                defaults["external_aircontrol_id"] = external_id
            if mac_address:
                defaults["mac_address"] = mac_address

            sector = self._resolve_default_sector(raw)
            if sector is not None:
                defaults["sector"] = sector

            if dry_run:
                exists = Device.objects.filter(**lookup).exists()
                created += int(not exists)
                updated += int(exists)
                continue

            _device, was_created = Device.objects.update_or_create(defaults=defaults, **lookup)
            created += int(was_created)
            updated += int(not was_created)

        return {"created": created, "updated": updated, "skipped": skipped, "total": len(raw_devices)}

    @staticmethod
    def _resolve_default_sector(raw_device: dict) -> Sector | None:
        site_external_id = _extract_site_external_id(raw_device)
        if not site_external_id:
            return None
        tower_site = TowerSite.objects.filter(external_aircontrol_id=site_external_id).first()
        if tower_site is None:
            return None
        return AirControlSyncService._ensure_default_sector(tower_site)
