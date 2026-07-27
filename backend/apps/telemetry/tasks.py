import logging

from celery import shared_task

from apps.telemetry.services.ingestion import collect_and_record_all_via_aircontrol, collect_and_record_via_snmp_ssh
from apps.telemetry.services.partitions import ensure_future_partitions

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def collect_via_aircontrol_task(self):
    return collect_and_record_all_via_aircontrol()


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def collect_via_snmp_ssh_task(self):
    return collect_and_record_via_snmp_ssh()


@shared_task
def ensure_partitions_task():
    created = ensure_future_partitions()
    return {"created": created}
