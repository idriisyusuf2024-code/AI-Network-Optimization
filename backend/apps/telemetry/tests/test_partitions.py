import datetime

import pytest

from apps.telemetry.services.partitions import (
    _month_bounds,
    drop_partitions_older_than,
    ensure_future_partitions,
    list_partitions,
)

pytestmark = pytest.mark.django_db


def test_month_bounds_handles_year_rollover():
    start, end = _month_bounds(datetime.date(2026, 12, 15), 1)
    assert start == datetime.date(2027, 1, 1)
    assert end == datetime.date(2027, 2, 1)


def test_month_bounds_handles_negative_offset():
    start, end = _month_bounds(datetime.date(2026, 1, 15), -2)
    assert start == datetime.date(2025, 11, 1)
    assert end == datetime.date(2025, 12, 1)


def test_ensure_future_partitions_is_idempotent():
    first_run = ensure_future_partitions(months_ahead=4)
    second_run = ensure_future_partitions(months_ahead=4)

    assert len(first_run) >= 1
    assert second_run == []
    assert len(list_partitions()) >= 4


def test_ensure_future_partitions_extends_when_asked_for_more():
    # Migration 0001 already creates the first 3 monthly partitions, so the
    # baseline here is 3, not 0 — this asserts growth relative to that.
    baseline = len(list_partitions())
    ensure_future_partitions(months_ahead=1)

    created = ensure_future_partitions(months_ahead=baseline + 2)

    assert len(created) == 2


def test_drop_partitions_older_than_removes_only_expired_ones():
    ensure_future_partitions(months_ahead=3)
    before = set(list_partitions())

    dropped = drop_partitions_older_than(months=0)

    after = set(list_partitions())
    # Nothing from "this month onward" should have been dropped.
    assert after == before
    assert dropped == []
