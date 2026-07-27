"""Ongoing partition lifecycle management for `TelemetryReading`.

The initial partitions are created by the hand-written 0001_initial
migration; this module is what keeps the table populated with fresh
partitions as time passes (via a daily Celery Beat task — see
`apps/telemetry/tasks.py`) and optionally trims old ones for retention.
"""

from __future__ import annotations

import datetime
import logging
import re

from django.db import connection

from apps.telemetry.models import TelemetryReading

logger = logging.getLogger(__name__)

_TABLE_NAME = TelemetryReading._meta.db_table
_PARTITION_NAME_RE = re.compile(rf"^{re.escape(_TABLE_NAME)}_y(\d{{4}})m(\d{{2}})$")


def _month_bounds(base: datetime.date, offset: int) -> tuple[datetime.date, datetime.date]:
    total_month_index = base.month - 1 + offset
    year = base.year + total_month_index // 12
    month = total_month_index % 12 + 1
    start = datetime.date(year, month, 1)
    end = datetime.date(year + 1, 1, 1) if month == 12 else datetime.date(year, month + 1, 1)
    return start, end


def ensure_future_partitions(months_ahead: int = 3) -> list[str]:
    """Idempotently create monthly partitions for the current month through
    `months_ahead - 1` months from now. Safe to call repeatedly (e.g. daily).
    """
    today = datetime.date.today()
    return ensure_partitions_for_range(today, _month_bounds(today, months_ahead - 1)[0])


def ensure_partitions_for_range(start_date: datetime.date, end_date: datetime.date) -> list[str]:
    """Idempotently create every monthly partition needed to cover
    `[start_date, end_date]` inclusive — handles past months too (e.g. a
    synthetic-data backfill spanning a month boundary), not just "today
    through N months ahead."
    """
    if connection.vendor != "postgresql":
        return []

    # "CREATE TABLE IF NOT EXISTS" reports the same command tag whether or
    # not it actually created anything, so existence has to be checked
    # up front to know what's genuinely new.
    existing = set(list_partitions())
    created = []

    month_starts = []
    cursor_date = datetime.date(start_date.year, start_date.month, 1)
    end_month_start = datetime.date(end_date.year, end_date.month, 1)
    while cursor_date <= end_month_start:
        month_starts.append(cursor_date)
        next_month = cursor_date.month % 12 + 1
        next_year = cursor_date.year + (1 if cursor_date.month == 12 else 0)
        cursor_date = datetime.date(next_year, next_month, 1)

    with connection.cursor() as db_cursor:
        for start in month_starts:
            end = datetime.date(start.year + 1, 1, 1) if start.month == 12 else datetime.date(start.year, start.month + 1, 1)
            partition_name = f"{_TABLE_NAME}_y{start.year}m{start.month:02d}"
            if partition_name in existing:
                continue
            db_cursor.execute(
                f"""
                CREATE TABLE IF NOT EXISTS {partition_name}
                PARTITION OF {_TABLE_NAME}
                FOR VALUES FROM (%s) TO (%s)
                """,
                [start.isoformat(), end.isoformat()],
            )
            created.append(partition_name)
            existing.add(partition_name)

    if created:
        logger.info("Created telemetry partitions: %s", created)
    return created


def list_partitions() -> list[str]:
    if connection.vendor != "postgresql":
        return []
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT inhrelid::regclass::text FROM pg_inherits WHERE inhparent = %s::regclass",
            [_TABLE_NAME],
        )
        return [row[0] for row in cursor.fetchall()]


def drop_partitions_older_than(months: int) -> list[str]:
    """Retention helper — drops whole monthly partitions older than
    `months` ago. Not scheduled by default; call explicitly (management
    command or an ops-triggered Celery task) once a retention policy is
    decided, since dropping a partition permanently deletes that data.
    """
    if connection.vendor != "postgresql":
        return []

    cutoff_start, _ = _month_bounds(datetime.date.today(), -months)
    dropped = []
    for partition in list_partitions():
        match = _PARTITION_NAME_RE.match(partition)
        if not match:
            continue
        year, month = int(match.group(1)), int(match.group(2))
        if datetime.date(year, month, 1) < cutoff_start:
            with connection.cursor() as cursor:
                cursor.execute(f"DROP TABLE IF EXISTS {partition}")
            dropped.append(partition)

    if dropped:
        logger.info("Dropped expired telemetry partitions: %s", dropped)
    return dropped
