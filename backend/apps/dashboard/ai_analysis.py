"""AI-powered "what's wrong with the network right now" analysis — the
second real LLM integration in AWNOS (see `apps.reports.services.narrative`
for the first). Feeds the same live signals `NOCAlertsView` already
surfaces plus the worst recent health scores to Gemini, asking it to
identify faulty devices with a root cause and recommendation each.

Deliberately self-contained rather than sharing code with `narrative.py`
— that module returns plain prose, this one needs Gemini's *structured*
output mode, a genuinely different response shape. If a third LLM use
case shows up, that's the right time to extract a shared client.

Same never-raise contract as `narrative.py`: returns `None` whenever
Gemini isn't configured, is unreachable, or returns something unusable
— callers must treat that as "analysis unavailable", never a 500.
"""

from __future__ import annotations

import json
import logging
from typing import Literal

from django.conf import settings
from pydantic import BaseModel

from apps.dashboard.services import gather_analysis_context

logger = logging.getLogger(__name__)


class FaultyDevice(BaseModel):
    device_id: int
    device_name: str
    issue: str
    root_cause: str
    recommendation: str
    severity: Literal["low", "medium", "high", "critical"]


class NetworkAnalysis(BaseModel):
    summary: str
    faulty_devices: list[FaultyDevice]


def _build_prompt(context: dict) -> str:
    return (
        "You are a network operations analyst for a wireless ISP. Analyze "
        "the following live monitoring data and identify what's wrong with "
        "the network right now.\n\n"
        f"Unresolved RF events: {context['unresolved_rf_events']}\n\n"
        f"High-risk devices (hardware failure prediction): {context['high_risk_devices']}\n\n"
        f"Devices with the lowest health scores in the last 24h, with a "
        f"contributing-factor breakdown (each factor is a 0-100 sub-score, "
        f"lower is worse): {context['worst_health_scores']}\n\n"
        f"Real upload/download throughput (Mbps) and connected client count "
        f"per device, measured from actual traffic counters (only present "
        f"for devices a collector has reported it for): "
        f"{context['device_throughput']}\n\n"
        f"Optimization recommendations already pending human approval "
        f"(don't propose a duplicate for a device already covered here — "
        f"reference the existing one instead): {context['pending_recommendations']}\n\n"
        "For every device that genuinely appears faulty or at risk in the "
        "data above, identify: what's wrong (issue), the most likely root "
        "cause, a concrete recommendation, and a severity rating. Use the "
        "throughput and connected-client figures specifically to judge "
        "whether a device is congested — e.g. high upload/download relative "
        "to its channel width and connected client count, alongside a "
        "degraded health score, points to congestion rather than a hardware "
        "or RF problem; call that out explicitly as 'congestion' when the "
        "data supports it, and don't label something congestion if the "
        "throughput data doesn't actually support it. Ground every root "
        "cause and recommendation ONLY in the data provided — do not "
        "invent metrics, causes, or devices not present above. If "
        "the data shows nothing genuinely wrong, return an empty "
        "faulty_devices list and say so plainly in the summary — do not "
        "invent problems on a quiet network. Also write a 2-3 sentence "
        "overall summary of network health right now."
    )


def analyze_network_health() -> dict | None:
    """Returns `{"summary": str, "faulty_devices": [...]}`, or `None` if
    unconfigured or the call fails for any reason (timeout, quota,
    malformed response).
    """
    if not settings.GEMINI_API_KEY:
        return None

    from google import genai
    from google.genai import types

    try:
        context = gather_analysis_context()
        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=_build_prompt(context),
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=NetworkAnalysis,
            ),
        )
        parsed = response.parsed
        if parsed is None:
            parsed = NetworkAnalysis.model_validate(json.loads(response.text))
        return parsed.model_dump()
    except Exception:
        logger.exception("Gemini network analysis failed")
        return None
