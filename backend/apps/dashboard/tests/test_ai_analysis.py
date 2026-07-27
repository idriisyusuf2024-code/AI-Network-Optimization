import pytest

from apps.dashboard.ai_analysis import FaultyDevice, NetworkAnalysis, analyze_network_health

pytestmark = pytest.mark.django_db


class _FakeResponse:
    def __init__(self, parsed=None, text=None):
        self.parsed = parsed
        self.text = text


class _FakeModels:
    def __init__(self, response=None, exc=None):
        self._response = response
        self._exc = exc

    def generate_content(self, model, contents, config):
        if self._exc:
            raise self._exc
        return self._response


class _FakeClient:
    def __init__(self, response=None, exc=None, **kwargs):
        self.models = _FakeModels(response, exc)


_SAMPLE_ANALYSIS = NetworkAnalysis(
    summary="One device is showing signs of RF interference.",
    faulty_devices=[
        FaultyDevice(
            device_id=1,
            device_name="Rocket-A",
            issue="Low health score driven by poor RSSI",
            root_cause="Weak signal strength (RSSI factor 10/100)",
            recommendation="Inspect alignment or increase transmit power",
            severity="high",
        )
    ],
)


def test_returns_none_when_unconfigured(settings, monkeypatch):
    settings.GEMINI_API_KEY = ""
    calls = []
    monkeypatch.setattr("google.genai.Client", lambda **kwargs: calls.append(kwargs))

    result = analyze_network_health()

    assert result is None
    assert calls == []


def test_returns_parsed_result_on_success(settings, monkeypatch):
    settings.GEMINI_API_KEY = "fake-key"
    monkeypatch.setattr(
        "google.genai.Client", lambda **kwargs: _FakeClient(response=_FakeResponse(parsed=_SAMPLE_ANALYSIS))
    )

    result = analyze_network_health()

    assert result == _SAMPLE_ANALYSIS.model_dump()
    assert result["faulty_devices"][0]["device_name"] == "Rocket-A"


def test_falls_back_to_json_text_when_parsed_is_none(settings, monkeypatch):
    settings.GEMINI_API_KEY = "fake-key"
    monkeypatch.setattr(
        "google.genai.Client",
        lambda **kwargs: _FakeClient(response=_FakeResponse(parsed=None, text=_SAMPLE_ANALYSIS.model_dump_json())),
    )

    result = analyze_network_health()

    assert result == _SAMPLE_ANALYSIS.model_dump()


def test_returns_none_on_api_error(settings, monkeypatch):
    settings.GEMINI_API_KEY = "fake-key"
    monkeypatch.setattr("google.genai.Client", lambda **kwargs: _FakeClient(exc=RuntimeError("quota exceeded")))

    result = analyze_network_health()

    assert result is None


def test_returns_none_on_malformed_json_fallback(settings, monkeypatch):
    settings.GEMINI_API_KEY = "fake-key"
    monkeypatch.setattr(
        "google.genai.Client", lambda **kwargs: _FakeClient(response=_FakeResponse(parsed=None, text="not json"))
    )

    result = analyze_network_health()

    assert result is None
