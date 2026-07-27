import pytest

from apps.reports.models import ReportStatus, ReportType
from apps.reports.tasks import generate_report_task
from apps.reports.tests.factories import ReportFactory

pytestmark = pytest.mark.django_db


def test_successful_generation_marks_completed():
    report = ReportFactory(report_type=ReportType.NETWORK_HEALTH)

    result = generate_report_task(report.pk)

    report.refresh_from_db()
    assert result["status"] == ReportStatus.COMPLETED
    assert report.status == ReportStatus.COMPLETED
    assert "rows" in report.data
    assert "summary" in report.data
    assert report.generated_at is not None


def test_generator_failure_marks_failed_and_records_error(monkeypatch):
    from apps.reports import tasks

    def _boom(period_start, period_end):
        raise ValueError("synthetic failure")

    monkeypatch.setitem(tasks._GENERATORS, ReportType.NETWORK_HEALTH, _boom)
    report = ReportFactory(report_type=ReportType.NETWORK_HEALTH)

    result = generate_report_task(report.pk)

    report.refresh_from_db()
    assert result["status"] == ReportStatus.FAILED
    assert report.status == ReportStatus.FAILED
    assert "synthetic failure" in report.error
