import logging

from celery import shared_task

from apps.devices.integrations.aircontrol.exceptions import AirControlError, AirControlNotConfiguredError
from apps.devices.integrations.aircontrol.service import AirControlSyncService

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def sync_aircontrol_devices_task(self):
    """Registered now so the sync can be invoked on demand (via the API's
    /devices/sync/ action) or wired to a periodic schedule once the
    telemetry collection cadence is defined in Phase 2.
    """
    try:
        return AirControlSyncService().sync()
    except AirControlNotConfiguredError as exc:
        logger.warning("Skipping AirControl sync: %s", exc)
        return {"skipped_reason": str(exc)}
    except AirControlError as exc:
        raise self.retry(exc=exc)
