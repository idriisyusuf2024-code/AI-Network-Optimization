"""Interference/hidden-node/anomaly hotspot map data — aggregates recent
`RFEvent` rows (Phase 3's rule-based RF event detection) into weighted
map points. Events with no resolvable location are skipped, not guessed.
"""

from __future__ import annotations

from datetime import timedelta

from django.utils import timezone

from apps.analytics.models import RFEvent, Severity

_SEVERITY_WEIGHT = {
    Severity.LOW: 1,
    Severity.MEDIUM: 2,
    Severity.HIGH: 3,
    Severity.CRITICAL: 4,
}


def _event_location(event: RFEvent):
    if event.device_id and event.device.location is not None:
        return event.device.location
    if event.sector_id and event.sector.tower_site.location is not None:
        return event.sector.tower_site.location
    return None


def interference_heatmap_points(hours: int = 24) -> list[dict]:
    """Weighted points for a client-side heatmap layer — weight scales
    with both how many events happened at a location and how severe they
    were. Points at the same rounded coordinate are merged so repeated
    events at one device/sector accumulate into a single hotspot.
    """
    since = timezone.now() - timedelta(hours=hours)
    events = RFEvent.objects.filter(detected_at__gte=since).select_related("device", "sector", "sector__tower_site")

    points_by_location: dict[tuple[float, float], dict] = {}
    for event in events:
        location = _event_location(event)
        if location is None:
            continue
        key = (round(location.x, 5), round(location.y, 5))
        point = points_by_location.setdefault(
            key,
            {
                "lat": location.y,
                "lon": location.x,
                "weight": 0,
                "event_count": 0,
                "sector_id": event.sector_id,
                "device_id": event.device_id,
            },
        )
        point["weight"] += _SEVERITY_WEIGHT.get(event.severity, 1)
        point["event_count"] += 1

    return sorted(points_by_location.values(), key=lambda p: p["weight"], reverse=True)
