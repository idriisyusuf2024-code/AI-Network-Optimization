"""Read-time aggregation over data other apps already compute — no new
models, no new inference, just Count/Avg summarization for a single
"what does the network look like right now" view per role. Cheap enough
to compute at request time at this data scale; caching is a future
optimization if it ever isn't.
"""

from __future__ import annotations

from datetime import timedelta

from django.db.models import Avg, Count
from django.utils import timezone

from apps.analytics.models import AIPrediction, HealthScore, PredictionType, RFEvent
from apps.automation.models import AutomationJob, JobStatus
from apps.customers.models import Subscriber
from apps.devices.models import Device
from apps.optimization.models import OptimizationRecommendation, RecommendationStatus
from apps.telemetry.models import TelemetryReading
from apps.towers.models import Sector, TowerSite

_RECENT_HEALTH_SCORE_WINDOW_HOURS = 24
_RECENT_PREDICTION_WINDOW_HOURS = 24


def _counts_by(queryset, field: str) -> dict:
    return {row[field]: row["count"] for row in queryset.values(field).annotate(count=Count("id"))}


def network_overview() -> dict:
    since_health = timezone.now() - timedelta(hours=_RECENT_HEALTH_SCORE_WINDOW_HOURS)

    return {
        "towers_by_status": _counts_by(TowerSite.objects.all(), "status"),
        "sectors_by_status": _counts_by(Sector.objects.all(), "status"),
        "devices_by_status": _counts_by(Device.objects.all(), "status"),
        "subscribers_by_status": _counts_by(Subscriber.objects.all(), "status"),
        "average_health_score": HealthScore.objects.filter(computed_at__gte=since_health).aggregate(avg=Avg("score"))[
            "avg"
        ],
        "unresolved_rf_events_by_severity": _counts_by(
            RFEvent.objects.filter(resolved_at__isnull=True), "severity"
        ),
        "pending_recommendations_count": OptimizationRecommendation.objects.filter(
            status=RecommendationStatus.PENDING
        ).count(),
        "pending_automation_jobs_count": AutomationJob.objects.filter(status=JobStatus.PENDING_APPROVAL).count(),
        "failed_automation_jobs_count": AutomationJob.objects.filter(status=JobStatus.FAILED).count(),
    }


def executive_summary() -> dict:
    since_health = timezone.now() - timedelta(hours=_RECENT_HEALTH_SCORE_WINDOW_HOURS)
    since_30_days = timezone.now() - timedelta(days=30)

    recent_recommendations = OptimizationRecommendation.objects.filter(created_at__gte=since_30_days)
    applied = recent_recommendations.filter(status=RecommendationStatus.APPLIED).count()
    rejected = recent_recommendations.filter(status=RecommendationStatus.REJECTED).count()
    decided = applied + rejected
    approval_rate = round(applied / decided, 3) if decided else None

    top_risk_sectors = list(
        RFEvent.objects.filter(resolved_at__isnull=True, sector__isnull=False)
        .values("sector_id", "sector__name")
        .annotate(open_event_count=Count("id"))
        .order_by("-open_event_count")[:5]
    )

    return {
        "total_subscribers": Subscriber.objects.count(),
        "average_health_score": HealthScore.objects.filter(computed_at__gte=since_health).aggregate(avg=Avg("score"))[
            "avg"
        ],
        "average_customer_experience_score": AIPrediction.objects.filter(
            prediction_type=PredictionType.CUSTOMER_EXPERIENCE, computed_at__gte=since_health
        ).aggregate(avg=Avg("predicted_value"))["avg"],
        "top_risk_sectors": top_risk_sectors,
        "recommendation_approval_rate_30d": approval_rate,
    }


def noc_alerts(limit: int = 50) -> dict:
    """The actionable feed: everything that currently needs a human."""
    since = timezone.now() - timedelta(hours=_RECENT_PREDICTION_WINDOW_HOURS)

    latest_hardware_predictions = AIPrediction.objects.filter(
        prediction_type=PredictionType.HARDWARE_FAILURE, computed_at__gte=since, device_id__isnull=False
    ).order_by("device_id", "-computed_at").distinct("device_id")
    high_risk_devices = [
        {
            "device_id": prediction.device_id,
            "risk_score": prediction.predicted_value,
            "risk_level": prediction.details.get("risk_level"),
            "computed_at": prediction.computed_at,
        }
        for prediction in latest_hardware_predictions
        if prediction.details.get("risk_level") in ("high", "critical")
    ][:limit]

    return {
        "unresolved_rf_events": list(
            RFEvent.objects.filter(resolved_at__isnull=True)
            .order_by("-detected_at")[:limit]
            .values("id", "event_type", "severity", "device_id", "sector_id", "detected_at")
        ),
        "high_risk_devices": high_risk_devices,
        "failed_automation_jobs": list(
            AutomationJob.objects.filter(status=JobStatus.FAILED)
            .order_by("-executed_at")[:limit]
            .values("id", "recommendation_id", "executed_at", "result")
        ),
        "pending_recommendations": list(
            OptimizationRecommendation.objects.filter(status=RecommendationStatus.PENDING)
            .order_by("-created_at")[:limit]
            .values("id", "sector_id", "recommendation_type", "risk_level", "created_at")
        ),
    }


def gather_analysis_context(limit_devices: int = 15) -> dict:
    """Live signals fed to the AI network analysis (`apps.dashboard.ai_analysis`)
    — reuses `noc_alerts()` verbatim plus the worst-scoring devices in the
    last 24h with their factor breakdown, so the model can explain *why*
    a device is unhealthy instead of just citing a number. Also includes
    real upload/download throughput per device (where a collector has
    reported it — e.g. `SSHTelemetryCollector`'s delta-from-cumulative-
    counters calculation) so the model has an actual congestion signal to
    reason from, not just connected-client counts.
    """
    since = timezone.now() - timedelta(hours=_RECENT_HEALTH_SCORE_WINDOW_HOURS)
    latest_scores = (
        HealthScore.objects.filter(computed_at__gte=since)
        .select_related("device")
        .order_by("device_id", "-computed_at")
        .distinct("device_id")
    )
    worst_health_scores = [
        {
            "device_id": hs.device_id,
            "device_name": hs.device.name,
            "score": hs.score,
            "confidence": hs.confidence,
            "factors": hs.factors,
        }
        for hs in sorted(latest_scores, key=lambda hs: hs.score)
    ][:limit_devices]

    latest_readings = (
        TelemetryReading.objects.filter(collected_at__gte=since)
        .select_related("device")
        .order_by("device_id", "-collected_at")
        .distinct("device_id")
    )
    device_throughput = [
        {
            "device_id": r.device_id,
            "device_name": r.device.name,
            "upload_mbps": r.throughput_rx_mbps,
            "download_mbps": r.throughput_tx_mbps,
            "connected_clients": r.connected_clients,
        }
        for r in latest_readings
        if r.throughput_rx_mbps is not None or r.throughput_tx_mbps is not None
    ][:limit_devices]

    context = noc_alerts()
    context["worst_health_scores"] = worst_health_scores
    context["device_throughput"] = device_throughput
    return context
