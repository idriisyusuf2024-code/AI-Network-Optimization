from datetime import timedelta

import pytest
from django.contrib.gis.geos import Point
from django.utils import timezone

from apps.analytics.models import RFEventType, Severity
from apps.analytics.tests.factories import RFEventFactory
from apps.devices.tests.factories import DeviceFactory
from apps.gis.services.heatmap import interference_heatmap_points

pytestmark = pytest.mark.django_db


def test_events_without_resolvable_location_are_skipped():
    device = DeviceFactory(location=None, sector=None)
    RFEventFactory(device=device, sector=None)

    assert interference_heatmap_points() == []


def test_events_at_same_location_are_merged_and_weighted_by_severity():
    device = DeviceFactory(location=Point(-97.74, 30.27), sector=None)
    RFEventFactory(device=device, sector=None, severity=Severity.LOW)
    RFEventFactory(device=device, sector=None, severity=Severity.CRITICAL, event_type=RFEventType.ANOMALY)

    points = interference_heatmap_points()

    assert len(points) == 1
    assert points[0]["event_count"] == 2
    assert points[0]["weight"] == 1 + 4  # low=1, critical=4


def test_events_outside_the_time_window_are_excluded():
    device = DeviceFactory(location=Point(-97.74, 30.27), sector=None)
    old_event = RFEventFactory(device=device, sector=None)
    old_event.detected_at = timezone.now() - timedelta(hours=48)
    old_event.save(update_fields=["detected_at"])

    assert interference_heatmap_points(hours=24) == []
    assert len(interference_heatmap_points(hours=72)) == 1


def test_points_sorted_by_weight_descending():
    quiet_device = DeviceFactory(location=Point(-97.74, 30.27), sector=None, mac_address="AA:BB:CC:00:00:01")
    noisy_device = DeviceFactory(location=Point(-97.75, 30.28), sector=None, mac_address="AA:BB:CC:00:00:02")
    RFEventFactory(device=quiet_device, sector=None, severity=Severity.LOW)
    RFEventFactory(device=noisy_device, sector=None, severity=Severity.CRITICAL)
    RFEventFactory(device=noisy_device, sector=None, severity=Severity.CRITICAL)

    points = interference_heatmap_points()

    assert points[0]["weight"] > points[1]["weight"]
