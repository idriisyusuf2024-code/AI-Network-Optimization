# Admin Guide

## RBAC roles

`apps.accounts.models.RoleChoices` — every user has exactly one role
(`User.role`), checked via `apps.accounts.rbac.HasRole(*roles)` and the
convenience shortcuts built on it (`IsAdminOrAbove`, `IsNOCOrAbove`,
`IsRFEngineerOrAbove`, `IsExecutiveOrAbove`). Roles are **not** a strict
hierarchy — `IsNOCOrAbove` and `IsRFEngineerOrAbove` are parallel silos,
not "NOC is below RF Engineer" or vice versa (an RF Engineer does not
automatically pass an `IsNOCOrAbove` check).

| Role | Can do |
|---|---|
| `super_admin` | Everything. |
| `administrator` | Everything except whatever's reserved for `super_admin` specifically (none currently). |
| `noc_engineer` | Trigger telemetry collection, analytics recompute, recommendation generation, request reports; read everything. |
| `rf_engineer` | Approve/reject recommendations; run ad-hoc RF simulations; approve/execute/rollback automation jobs; read everything. |
| `operations` | Write-capable on operational resources (towers/devices/customers CRUD); read everything. |
| `read_only` | Read everything, write nothing. |
| `executive` | Executive dashboard summary, generate reports; read everything. |

Every role is also mirrored to a Django `Group` of the same name
(`apps/accounts/signals.py`, seeded automatically on `migrate`), so
finer-grained per-model overrides can still be layered on top through
the standard Django Group/Permission tables if ever needed.

### Creating users

Via Django admin (`/admin/`, superuser required) or the API —
`POST /api/v1/users/` (`apps.accounts.views.UserViewSet`, router-registered
in `apps/accounts/urls.py`), admin-role-gated. Set `role` explicitly; it
defaults to `read_only` if omitted.

## Credentials configuration

All device-facing credentials are **global, env-based only** — never
stored per-device in the database (would mean plaintext secrets in a DB
column with no encryption infrastructure):

- `AIRCONTROL_BASE_URL` / `AIRCONTROL_AUTH_MODE` (`api_key` or
  `session`) / `AIRCONTROL_API_KEY` or `AIRCONTROL_USERNAME`+
  `AIRCONTROL_PASSWORD` — the primary telemetry/inventory path
  (`apps/devices/integrations/aircontrol/`).
- `SNMP_DEFAULT_COMMUNITY` — fallback collector for devices AirControl
  doesn't cover.
- `SSH_DEFAULT_USERNAME` / `SSH_DEFAULT_PASSWORD` — fallback telemetry
  collector **and** the automation config-push mechanism
  (`apps/automation/services/device_push.py`) share these same
  credentials, since both talk to the same fleet.

## The automatic-execution safety gate

`AUTOMATION_ALLOW_AUTOMATIC_EXECUTION` defaults to `False` and should
stay that way until the AirOS `mca-config` command syntax in
`apps/automation/services/device_push.py` has been confirmed against
real hardware — it's explicitly flagged `UNVERIFIED` in that file's
docstring, the single lowest-confidence piece of the whole platform
(reconfiguring live radios, not just reading them).

Even when enabled, automatic mode only applies to a recommendation that
clears **both** bars:
- `AUTOMATION_AUTOMATIC_MIN_CONFIDENCE` (default `0.85`) — the
  recommendation's own `confidence_score`.
- `AUTOMATION_AUTOMATIC_MAX_RISK_LEVEL` (default `low`) — the
  recommendation's `risk_level` must be at or below this.

Every execution — automatic or manual — still goes through
`apps/automation/services/executor.py`'s safety checks regardless:
drift detection (refuses to execute if the sector's live config has
changed since the backing simulation ran), dry-run-by-default, and an
automatic rollback attempt on any real-execution failure.

## Celery Beat schedule

Auto-seeded on every `migrate` (each app's `apps.py` `post_migrate`
signal — zero manual setup). Confirmed live:

| Task | Schedule | What it does |
|---|---|---|
| `telemetry.collect_via_aircontrol` | every 300s (`AIRCONTROL_TELEMETRY_POLL_INTERVAL_SECONDS`) | Bulk-fetch metrics from AirControl for every device with an AirControl identity. |
| `telemetry.ensure_partitions` | daily | Keeps `TelemetryReading`'s monthly partitions ahead of writes. |
| `analytics.run_device_analytics` | every 30 min | Per-device health score + anomaly/interference/hidden-node detection + hardware risk. |
| `analytics.run_congestion_capacity_forecasts` | hourly | Per-sector congestion/trend/capacity forecasting. |
| `analytics.run_customer_experience_scoring` | hourly | Per-subscriber experience scoring. |
| `optimization.generate_recommendations` | every 6 hours | Runs all 6 recommendation generators across every sector/tower. |
| `automation.execute_scheduled_jobs` | every 5 min | Executes any `AutomationJob` whose `scheduled_for` has passed. |

Adjust via Django admin (`/admin/django_celery_beat/periodictask/`) or
the `django_celery_beat` API — changing the interval doesn't need a code
deploy, but adding/renaming a *task* does, and requires a
`celery-worker`/`celery-beat` restart (see
[`deploy-guide.md`](deploy-guide.md#the-one-gotcha-that-actually-carries-into-production)).

## Synthetic telemetry backfill

`python manage.py generate_synthetic_telemetry --days 14` — generates
realistic historical telemetry with a few deliberately injected patterns
(interference/hidden-node signatures, rising hardware risk, growing
congestion) so every analytics service can be exercised without waiting
on real device history. Tagged `source=synthetic` so it's always
queryably distinguishable from real data (`--clear` removes prior
synthetic rows before regenerating).

**Development/demo only — never run against a production database.**
