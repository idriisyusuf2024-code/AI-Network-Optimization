import logging

from celery import shared_task
from django.utils import timezone

from apps.reports.models import Report, ReportStatus, ReportType
from apps.reports.services import generators
from apps.reports.services.narrative import generate_narrative

logger = logging.getLogger(__name__)

_GENERATORS = {
    ReportType.NETWORK_HEALTH: generators.generate_network_health_report,
    ReportType.CAPACITY_PLANNING: generators.generate_capacity_planning_report,
    ReportType.OPTIMIZATION_ACTIVITY: generators.generate_optimization_activity_report,
    ReportType.CUSTOMER_EXPERIENCE: generators.generate_customer_experience_report,
}


@shared_task
def generate_report_task(report_id: int) -> dict:
    """Runs the generator matching `report.report_type` and persists the
    result. On failure, the report is marked `failed` with the error
    recorded — never silently dropped (same honest-failure pattern as
    `apps.automation.services.executor.execute_due_scheduled_jobs`).
    """
    report = Report.objects.get(pk=report_id)
    generator = _GENERATORS[report.report_type]

    # The whole generate-and-persist flow is covered, not just the
    # generator call — a failure at save time (e.g. non-JSON-serializable
    # data slipping through a generator) must still land the report in
    # `failed` with a recorded error, not leave it stuck at `pending`.
    try:
        data = generator(report.period_start, report.period_end)
        report.data = data
        report.status = ReportStatus.COMPLETED
        report.generated_at = timezone.now()
        # `generate_narrative` never raises (see its own docstring) — a
        # narrative failure must never turn a successful report into a
        # failed one, it just leaves `narrative` blank.
        report.narrative = generate_narrative(
            report.report_type, data.get("summary", {}), report.period_start, report.period_end
        ) or ""
        report.save(update_fields=["data", "status", "generated_at", "narrative"])
    except Exception as exc:
        report.status = ReportStatus.FAILED
        report.error = str(exc)
        report.save(update_fields=["status", "error"])
        logger.exception("Report generation failed for report %s (%s)", report.pk, report.report_type)
        return {"report_id": report.pk, "status": ReportStatus.FAILED}

    return {"report_id": report.pk, "status": ReportStatus.COMPLETED}
