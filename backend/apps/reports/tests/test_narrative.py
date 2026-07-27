from datetime import datetime, timezone

import pytest

from apps.reports.models import ReportStatus, ReportType
from apps.reports.services.narrative import generate_narrative
from apps.reports.tasks import generate_report_task
from apps.reports.tests.factories import ReportFactory

pytestmark = pytest.mark.django_db

_PERIOD_START = datetime(2026, 1, 1, tzinfo=timezone.utc)
_PERIOD_END = datetime(2026, 1, 31, tzinfo=timezone.utc)


class _FakeResponse:
    def __init__(self, text):
        self.text = text


class _FakeModels:
    def __init__(self, response=None, exc=None):
        self._response = response
        self._exc = exc

    def generate_content(self, model, contents):
        if self._exc:
            raise self._exc
        return self._response


class _FakeClient:
    def __init__(self, response=None, exc=None, **kwargs):
        self.models = _FakeModels(response, exc)


def test_generate_narrative_returns_none_when_unconfigured(settings, monkeypatch):
    settings.GEMINI_API_KEY = ""
    calls = []
    monkeypatch.setattr("google.genai.Client", lambda **kwargs: calls.append(kwargs))

    result = generate_narrative(ReportType.NETWORK_HEALTH, {"device_count": 2}, _PERIOD_START, _PERIOD_END)

    assert result is None
    assert calls == []


def test_generate_narrative_returns_text_on_success(settings, monkeypatch):
    settings.GEMINI_API_KEY = "fake-key"
    monkeypatch.setattr("google.genai.Client", lambda **kwargs: _FakeClient(response=_FakeResponse(" Real narrative. ")))

    result = generate_narrative(ReportType.NETWORK_HEALTH, {"device_count": 2}, _PERIOD_START, _PERIOD_END)

    assert result == "Real narrative."


def test_generate_narrative_returns_none_on_api_error(settings, monkeypatch):
    settings.GEMINI_API_KEY = "fake-key"
    monkeypatch.setattr("google.genai.Client", lambda **kwargs: _FakeClient(exc=RuntimeError("quota exceeded")))

    result = generate_narrative(ReportType.NETWORK_HEALTH, {"device_count": 2}, _PERIOD_START, _PERIOD_END)

    assert result is None


def test_generate_narrative_returns_none_for_empty_text(settings, monkeypatch):
    settings.GEMINI_API_KEY = "fake-key"
    monkeypatch.setattr("google.genai.Client", lambda **kwargs: _FakeClient(response=_FakeResponse("   ")))

    result = generate_narrative(ReportType.NETWORK_HEALTH, {"device_count": 2}, _PERIOD_START, _PERIOD_END)

    assert result is None


def test_generate_report_task_saves_narrative_on_success(monkeypatch):
    from apps.reports import tasks

    monkeypatch.setattr(tasks, "generate_narrative", lambda *args, **kwargs: "A generated summary.")
    report = ReportFactory(report_type=ReportType.NETWORK_HEALTH)

    result = generate_report_task(report.pk)

    report.refresh_from_db()
    assert result["status"] == ReportStatus.COMPLETED
    assert report.status == ReportStatus.COMPLETED
    assert report.narrative == "A generated summary."


def test_generate_report_task_completes_with_blank_narrative_when_generation_fails(monkeypatch):
    from apps.reports import tasks

    monkeypatch.setattr(tasks, "generate_narrative", lambda *args, **kwargs: None)
    report = ReportFactory(report_type=ReportType.NETWORK_HEALTH)

    result = generate_report_task(report.pk)

    report.refresh_from_db()
    assert result["status"] == ReportStatus.COMPLETED
    assert report.status == ReportStatus.COMPLETED
    assert report.narrative == ""
