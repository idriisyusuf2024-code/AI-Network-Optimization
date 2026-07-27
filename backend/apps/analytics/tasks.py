import logging

from celery import shared_task

from apps.analytics.services import (
    anomaly_detection,
    congestion_capacity,
    customer_experience,
    hardware_failure_risk,
    health_score,
    interference_detection,
)
from apps.analytics.services.features import InsufficientDataError
from apps.customers.models import Subscriber
from apps.devices.models import Device
from apps.towers.models import Sector

logger = logging.getLogger(__name__)


@shared_task
def run_device_analytics_task():
    """Health score + anomaly detection + interference/hidden-node +
    hardware failure risk for every device with enough recent telemetry —
    consolidated into one task since they all fetch the same device's
    telemetry window.
    """
    processed = skipped = errors = 0

    for device in Device.objects.all():
        try:
            health_score.compute_for_device(device)
            anomaly_detection.detect_for_device(device)
            interference_detection.detect_for_device(device)
            hardware_failure_risk.compute_for_device(device)
            processed += 1
        except InsufficientDataError:
            skipped += 1
        except Exception:
            logger.exception("Device analytics failed for device %s", device.pk)
            errors += 1

    result = {"processed": processed, "skipped": skipped, "errors": errors}
    logger.info("Device analytics run complete: %s", result)
    return result


@shared_task
def run_congestion_capacity_forecasts_task():
    """Trend analysis + congestion prediction + capacity forecast for
    every sector with enough recent utilization history.
    """
    processed = skipped = errors = 0

    for sector in Sector.objects.all():
        try:
            congestion_capacity.analyze_trend(sector)
            congestion_capacity.predict_congestion(sector)
            congestion_capacity.forecast_capacity(sector)
            processed += 1
        except InsufficientDataError:
            skipped += 1
        except Exception:
            logger.exception("Congestion/capacity forecast failed for sector %s", sector.pk)
            errors += 1

    result = {"processed": processed, "skipped": skipped, "errors": errors}
    logger.info("Congestion/capacity forecast run complete: %s", result)
    return result


@shared_task
def run_customer_experience_scoring_task():
    """Customer experience score for every subscriber with an associated
    device and enough recent telemetry.
    """
    processed = skipped = errors = 0

    for subscriber in Subscriber.objects.exclude(device__isnull=True):
        try:
            result = customer_experience.compute_for_subscriber(subscriber)
            if result is None:
                skipped += 1
            else:
                processed += 1
        except InsufficientDataError:
            skipped += 1
        except Exception:
            logger.exception("Customer experience scoring failed for subscriber %s", subscriber.pk)
            errors += 1

    summary = {"processed": processed, "skipped": skipped, "errors": errors}
    logger.info("Customer experience scoring run complete: %s", summary)
    return summary
