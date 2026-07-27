"""Turns a report's already-computed `summary` dict into a short
natural-language executive-summary paragraph via Google Gemini — the
first real LLM call anywhere in AWNOS (everything in `apps.analytics` is
classical ML/heuristics by deliberate choice, see that app's docstrings).

Deliberately built to never be able to break report generation itself:
returns `None` (never raises) whenever Gemini isn't configured, is
unreachable, or returns something unusable — the tabular `rows`/`summary`
data from the generators is the report's real value; this is a bonus.
"""

from __future__ import annotations

import logging

from django.conf import settings

from apps.reports.models import ReportType

logger = logging.getLogger(__name__)

_REPORT_TYPE_LABELS = {
    ReportType.NETWORK_HEALTH: "Network Health",
    ReportType.CAPACITY_PLANNING: "Capacity Planning",
    ReportType.OPTIMIZATION_ACTIVITY: "Optimization Activity",
    ReportType.CUSTOMER_EXPERIENCE: "Customer Experience",
}


def _build_prompt(report_type: str, summary: dict, period_start, period_end) -> str:
    label = _REPORT_TYPE_LABELS.get(report_type, report_type)
    return (
        f"You are writing a short executive-summary paragraph for a wireless "
        f"ISP's '{label}' operational report covering "
        f"{period_start:%Y-%m-%d} to {period_end:%Y-%m-%d}.\n\n"
        f"Aggregated data for this period:\n{summary}\n\n"
        "Write 2-4 plain-English sentences summarizing what this data means "
        "for a network operations team. State only what the data supports — "
        "do not invent numbers or causes not present above. No headings, no "
        "bullet points, no markdown, just the paragraph."
    )


def generate_narrative(report_type: str, summary: dict, period_start, period_end) -> str | None:
    """Returns Gemini's generated paragraph, or `None` if unconfigured or
    the call fails for any reason (timeout, quota, malformed response).
    """
    if not settings.GEMINI_API_KEY:
        return None

    from google import genai

    try:
        client = genai.Client(api_key=settings.GEMINI_API_KEY)
        response = client.models.generate_content(
            model=settings.GEMINI_MODEL,
            contents=_build_prompt(report_type, summary, period_start, period_end),
        )
        text = (response.text or "").strip()
        return text or None
    except Exception:
        logger.exception("Gemini narrative generation failed for report_type=%s", report_type)
        return None
