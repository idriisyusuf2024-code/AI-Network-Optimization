"""One function per `ReportType`, each `(period_start, period_end) -> dict`.
Every generator is a straight aggregation of data other phases already
computed — no new inference, just packaging + a date-range filter. Every
returned dict carries a `rows` key (flat list of dicts, for CSV export)
and a `summary` key (for the JSON view), so the REST layer and CSV export
handle every report type identically regardless of which generator ran.
"""

from __future__ import annotations

from django.db.models import Avg, Count

from apps.analytics.models import AIPrediction, HealthScore, PredictionType, RFEvent
from apps.automation.models import AutomationJob
from apps.optimization.models import OptimizationRecommendation, RecommendationStatus

_POOR_CUSTOMER_EXPERIENCE_THRESHOLD = 40.0


def generate_network_health_report(period_start, period_end) -> dict:
    health_scores = HealthScore.objects.filter(computed_at__gte=period_start, computed_at__lt=period_end)

    rows = list(
        health_scores.values("device_id", "device__name")
        .annotate(average_score=Avg("score"), sample_count=Count("id"))
        .order_by("device_id")
    )

    rf_events = RFEvent.objects.filter(detected_at__gte=period_start, detected_at__lt=period_end)
    events_by_type = {row["event_type"]: row["count"] for row in rf_events.values("event_type").annotate(count=Count("id"))}
    events_by_severity = {
        row["severity"]: row["count"] for row in rf_events.values("severity").annotate(count=Count("id"))
    }

    return {
        "rows": rows,
        "summary": {
            "device_count": len(rows),
            "average_score_overall": health_scores.aggregate(avg=Avg("score"))["avg"],
            "rf_events_by_type": events_by_type,
            "rf_events_by_severity": events_by_severity,
        },
    }


def generate_capacity_planning_report(period_start, period_end) -> dict:
    predictions = AIPrediction.objects.filter(
        prediction_type__in=[PredictionType.CONGESTION, PredictionType.CAPACITY_FORECAST],
        computed_at__gte=period_start,
        computed_at__lt=period_end,
        sector__isnull=False,
    ).select_related("sector")

    rows = [
        {
            "sector_id": prediction.sector_id,
            "sector_name": prediction.sector.name,
            "prediction_type": prediction.prediction_type,
            "predicted_value": prediction.predicted_value,
            "confidence_score": prediction.confidence_score,
            "horizon": prediction.horizon,
            "computed_at": prediction.computed_at.isoformat(),
        }
        for prediction in predictions
    ]

    return {
        "rows": rows,
        "summary": {
            "sector_count": len({row["sector_id"] for row in rows}),
            "average_confidence": round(sum(r["confidence_score"] for r in rows) / len(rows), 3) if rows else None,
        },
    }


def generate_optimization_activity_report(period_start, period_end) -> dict:
    recommendations = OptimizationRecommendation.objects.filter(
        created_at__gte=period_start, created_at__lt=period_end
    )
    jobs = AutomationJob.objects.filter(created_at__gte=period_start, created_at__lt=period_end)

    rows = [
        {**row, "created_at": row["created_at"].isoformat()}
        for row in recommendations.values(
            "id", "sector_id", "recommendation_type", "status", "risk_level", "confidence_score", "created_at"
        ).order_by("created_at")
    ]

    by_status = {row["status"]: row["count"] for row in recommendations.values("status").annotate(count=Count("id"))}
    by_type = {
        row["recommendation_type"]: row["count"]
        for row in recommendations.values("recommendation_type").annotate(count=Count("id"))
    }
    jobs_by_status = {row["status"]: row["count"] for row in jobs.values("status").annotate(count=Count("id"))}

    applied = by_status.get(RecommendationStatus.APPLIED, 0)
    rejected = by_status.get(RecommendationStatus.REJECTED, 0)
    decided = applied + rejected

    return {
        "rows": rows,
        "summary": {
            "recommendations_by_status": by_status,
            "recommendations_by_type": by_type,
            "automation_jobs_by_status": jobs_by_status,
            "approval_rate": round(applied / decided, 3) if decided else None,
        },
    }


def generate_customer_experience_report(period_start, period_end) -> dict:
    predictions = AIPrediction.objects.filter(
        prediction_type=PredictionType.CUSTOMER_EXPERIENCE, computed_at__gte=period_start, computed_at__lt=period_end
    )

    rows = [
        {
            "subscriber_id": prediction.details.get("subscriber_id"),
            "subscriber_account_number": prediction.details.get("subscriber_account_number"),
            "score": prediction.predicted_value,
            "label": prediction.details.get("label"),
            "computed_at": prediction.computed_at.isoformat(),
        }
        for prediction in predictions
    ]

    return {
        "rows": rows,
        "summary": {
            "subscriber_count": len(rows),
            "average_score": round(sum(r["score"] for r in rows) / len(rows), 2) if rows else None,
            "poor_experience_count": sum(
                1 for r in rows if r["score"] is not None and r["score"] < _POOR_CUSTOMER_EXPERIENCE_THRESHOLD
            ),
        },
    }
