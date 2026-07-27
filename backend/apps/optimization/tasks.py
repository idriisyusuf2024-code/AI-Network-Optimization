import logging

from celery import shared_task

from apps.analytics.services.features import InsufficientDataError
from apps.optimization.services import recommendations
from apps.optimization.services.rf_simulation import SectorNotConfiguredForSimulationError
from apps.towers.models import Sector, TowerSite

logger = logging.getLogger(__name__)

_SECTOR_GENERATORS = [
    recommendations.generate_channel_selection_recommendation,
    recommendations.generate_tx_power_recommendation,
    recommendations.generate_channel_width_recommendation,
    recommendations.generate_client_redistribution_recommendation,
]

_TOWER_GENERATORS = [
    recommendations.generate_sector_load_balancing_recommendation,
    recommendations.generate_frequency_planning_recommendation,
]


@shared_task
def generate_recommendations_task():
    """Runs all six recommendation generators across every sector/tower —
    each generator is itself responsible for deciding whether anything
    actionable applies (returning None when it doesn't) rather than
    fabricating a recommendation to fill a quota.
    """
    created = skipped = errors = 0

    for sector in Sector.objects.all():
        for generator in _SECTOR_GENERATORS:
            try:
                result = generator(sector)
                created += int(result is not None)
                skipped += int(result is None)
            except (InsufficientDataError, SectorNotConfiguredForSimulationError):
                skipped += 1
            except Exception:
                logger.exception("Recommendation generator %s failed for sector %s", generator.__name__, sector.pk)
                errors += 1

    for tower in TowerSite.objects.all():
        for generator in _TOWER_GENERATORS:
            try:
                result = generator(tower)
                created += int(result is not None)
                skipped += int(result is None)
            except (InsufficientDataError, SectorNotConfiguredForSimulationError):
                skipped += 1
            except Exception:
                logger.exception("Recommendation generator %s failed for tower %s", generator.__name__, tower.pk)
                errors += 1

    result = {"created": created, "skipped": skipped, "errors": errors}
    logger.info("Recommendation generation run complete: %s", result)
    return result
