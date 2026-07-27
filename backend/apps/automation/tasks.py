import logging

from celery import shared_task

from apps.automation.services.executor import execute_due_scheduled_jobs

logger = logging.getLogger(__name__)


@shared_task
def execute_scheduled_jobs_task():
    result = execute_due_scheduled_jobs()
    logger.info("Scheduled job execution sweep complete: %s", result)
    return result
