# AWNOS — AI-Powered Autonomous Wireless Network Optimization Platform

Enterprise platform that integrates with an existing Ubiquiti AirControl NMS
to provide AI-driven analytics, prediction, optimization, automation and
executive dashboards for a wireless ISP (67 tower sites, 1,020 AirMax
sectors, 11,000+ subscribers). AWNOS does not replace AirControl.

This repository was built in six phases (see `Development Strategy` in
the original spec) and is now feature-complete across all of them.

- **Phase 1 — Foundation**: a Dockerized Django 5 + DRF + PostgreSQL/PostGIS
  + Redis + Celery + Channels backend with JWT auth, full RBAC, MFA,
  password reset, session management, audit logging, and CRUD APIs for
  accounts, towers/sectors, devices (with an AirControl inventory
  connector), and subscribers.
- **Phase 2 — Telemetry**: collecting live device metrics (AirControl
  primary, SNMP/SSH fallback), storing history in a PostgreSQL table
  range-partitioned for millions of rows, and pushing live updates over
  WebSockets. See "Telemetry" below.
- **Phase 3 — AI Analytics**: health scoring, anomaly detection,
  interference/hidden-node detection, congestion/trend/capacity
  forecasting, hardware failure risk, and customer experience scoring —
  built on top of the telemetry history from Phase 2. See "AI Analytics"
  below.
- **Phase 4 — Optimization**: a physics-based Digital RF Twin, a
  6-generator recommendation engine, and an approve/execute/rollback
  automation workflow with mandatory safety checks (dry-run by default,
  drift detection, automatic-execution gating).
- **Phase 5 — Dashboards & GIS**: NOC/executive aggregation endpoints,
  an interactive network-map/coverage/interference-heatmap API, generated
  operational reports, and signal-driven in-app + email notifications.
- **Phase 6 — Production**: a corrected ASGI-serving production Docker
  image, Nginx + Kubernetes deployment paths, and the full documentation
  set in [`docs/`](docs/) (architecture, ER diagram, deploy/admin/user
  guides).

## Stack

- Python 3.13, Django 5, Django REST Framework
- PostgreSQL 16 + PostGIS (GeoDjango)
- Redis, Celery (worker + beat), Django Channels (ASGI/WebSockets)
- JWT auth (djangorestframework-simplejwt) + django-otp (TOTP MFA)
- drf-spectacular (OpenAPI / Swagger)
- pysnmp (SNMP) + netmiko (SSH) telemetry collectors
- pandas, NumPy, scikit-learn, XGBoost (AI analytics)
- Docker / Docker Compose (dev + production targets), Gunicorn + Uvicorn
  (ASGI), Nginx, Kubernetes manifests (`k8s/`)

## Getting started

1. Copy the environment template and fill in secrets:

   ```bash
   cp backend/.env.example backend/.env
   ```

   At minimum, set `DJANGO_SECRET_KEY`. Leave `AIRCONTROL_*` blank until
   you're ready to point the connector at a real AirControl instance — the
   sync command degrades gracefully (no-ops with a warning) when
   `AIRCONTROL_BASE_URL` is unset.

2. Build and start everything:

   ```bash
   docker compose up --build
   ```

   This starts PostGIS, Redis, the Django backend (`:8000`), a Celery
   worker, and Celery beat.

3. In a second terminal, generate and apply migrations, then create an
   admin account:

   ```bash
   docker compose exec backend python manage.py makemigrations
   docker compose exec backend python manage.py migrate
   docker compose exec backend python manage.py createsuperuser
   ```

4. Explore the API:
   - Swagger UI: http://localhost:8000/api/v1/schema/swagger-ui/
   - ReDoc: http://localhost:8000/api/v1/schema/redoc/
   - Health check: http://localhost:8000/api/v1/health/
   - Django admin: http://localhost:8000/admin/

5. Run the test suite:

   ```bash
   docker compose exec backend pytest
   ```

**Note:** unlike the `backend` service (which autoreloads on file changes),
`celery-worker` does not — it registers tasks once at process startup. After
adding or renaming a Celery task, run
`docker compose restart celery-worker celery-beat` or the new task will be
rejected with "Received unregistered task."

## Authentication & RBAC

- `POST /api/v1/auth/token/` — obtain a JWT pair. Include `otp_token` if
  MFA is enabled on the account.
- `POST /api/v1/auth/token/refresh/`, `POST /api/v1/auth/logout/`
- `POST /api/v1/auth/mfa/setup|verify|disable/`
- `POST /api/v1/auth/password-reset/request|confirm/`, `POST /api/v1/auth/change-password/`
- `GET /api/v1/auth/sessions/`, `DELETE /api/v1/auth/sessions/<id>/`
- `GET /api/v1/auth/login-history/`
- `GET/POST/PATCH/DELETE /api/v1/users/` — admin-managed user directory
- `GET/PATCH /api/v1/auth/me/` — self-service profile

Seven roles are supported (`accounts.RoleChoices`): Super Admin,
Administrator, NOC Engineer, RF Engineer, Operations, Read Only, Executive.
Every user is mirrored into a same-named Django Group so fine-grained
per-model permissions can be layered on top of the coarse role check via
the standard admin Group/Permission tables.

## AirControl inventory sync

`apps/devices/integrations/aircontrol/` implements a pluggable connector:
`AirControlClient` + an `AirControlAuthStrategy` (API key header or
username/password session login, selected via `AIRCONTROL_AUTH_MODE`).

`AirControlSyncService` pulls **Sites** and **Devices** from AirControl and
idempotently upserts them:

- Sites → `TowerSite` (name, code, coordinates if AirControl reports them).
- Devices → `Device`, matched to their site's `TowerSite`.

AirControl has no concept of RF sectors (azimuth/beamwidth/frequency
planning is knowledge that lives with your RF team, not the NMS), so every
synced site automatically gets one placeholder "Default Sector (auto-
created)" that its devices attach to — nothing is left unimported. Once
your RF team defines the real, azimuth-differentiated sectors for a site
via the existing `/api/v1/sectors/` API, reassign devices to them — a
one-time, ~1,000-row task instead of manually entering 11,000+ devices.

The exact AirControl field names used (`site_id` on a device, `lat`/`lng`
on a site, etc.) are best-effort guesses documented at the top of
`apps/devices/integrations/aircontrol/service.py` — adjust them once you
have real API access to confirm the actual response shape. If
`/api/sites` isn't reachable at all, device sync still proceeds; devices
just won't be linked to a tower until sites are available.

Once real credentials are available, set `AIRCONTROL_BASE_URL` and either
`AIRCONTROL_API_KEY` or `AIRCONTROL_USERNAME`/`AIRCONTROL_PASSWORD` in
`backend/.env`, then run:

```bash
docker compose exec backend python manage.py sync_aircontrol_devices --dry-run
docker compose exec backend python manage.py sync_aircontrol_devices
```

The same logic is available as a Celery task
(`apps.devices.tasks.sync_aircontrol_devices_task`) and via
`POST /api/v1/devices/sync/` (NOC Engineer role or above), which enqueues
the task asynchronously.

## Telemetry

`apps/telemetry/` collects device metrics and stores/streams them:

- **Storage**: `TelemetryReading` is a PostgreSQL table range-partitioned
  by `collected_at` (monthly) — required at "millions of rows" scale so
  time-range queries only scan relevant partitions. The migration is
  hand-written (Django has no native partitioning support); see the model
  and migration docstrings before touching this table's schema. Partitions
  are kept 3 months ahead automatically by a daily Celery Beat task
  (`docker compose exec backend python manage.py ensure_telemetry_partitions`
  to run it manually).
- **Collection**: `apps/telemetry/collectors/` — `AirControlTelemetryCollector`
  is the primary path (one bulk API call covers the fleet, polled every
  `AIRCONTROL_TELEMETRY_POLL_INTERVAL_SECONDS`, default 300s, via the
  `telemetry.collect_via_aircontrol` Celery Beat task seeded automatically).
  `SNMPTelemetryCollector` and `SSHTelemetryCollector` are fallback,
  per-device strategies for devices AirControl doesn't cover — both are
  built against best-effort, clearly-flagged assumptions (see the
  `UNVERIFIED` OID constants in `collectors/snmp.py` especially) since
  there's no live device access yet to confirm exact field names/OIDs
  against. Trigger a manual collection with
  `docker compose exec backend python manage.py collect_telemetry --dry-run`
  or `POST /api/v1/telemetry/collect/` (NOC Engineer role or above).
- **API**: `GET /api/v1/telemetry/` (cursor-paginated, filterable by
  `device`, `sector`, `source`, `status`, `collected_after`/`collected_before`)
  and `GET /api/v1/devices/{id}/telemetry/latest/`. Read-only — telemetry
  is machine-collected, never POSTed by users.
- **Live streaming**: `ws://<host>/ws/telemetry/?token=<JWT access token>`.
  Browsers can't set an `Authorization` header during the WebSocket
  handshake, so the JWT goes in the query string instead (see
  `apps/accounts/middleware.py:JWTAuthMiddleware`). After connecting, send
  `{"action": "subscribe", "device_id": N}` or `{"action": "subscribe", "sector_id": N}`
  to receive `{"type": "telemetry.reading", ...}` pushes for just that
  device/sector — not a global firehose, so this scales to the real fleet
  size.

## AI Analytics

`apps/analytics/` turns telemetry history into health scores, predictions,
and RF events. Six services (`apps/analytics/services/`) cover all nine
capabilities named in the spec, grouped where the underlying computation
is genuinely the same rather than fragmented per bullet point:

- **Health Score Generation** (`health_score.py`) — an explainable
  weighted composite (RSSI, CCQ, packet loss, retransmissions, uptime
  stability, CPU/memory headroom), not a black-box model, so NOC/RF
  engineers can see *why* a score dropped.
- **Anomaly Detection** (`anomaly_detection.py`) — sklearn
  `IsolationForest` fit on a device's own recent telemetry; "anomalous"
  is decided by how many standard deviations the latest reading's score
  sits from that device's own distribution rather than IsolationForest's
  built-in `contamination="auto"` boundary, which isn't well-calibrated
  for the small (~20-30 sample) per-device windows used here.
- **Interference Detection + Hidden Node Detection** (`interference_detection.py`)
  — rule-based RF signatures: interference is noise floor rising while
  RSSI holds steady but CCQ drops (vs. a signal/alignment problem, where
  RSSI would drop too); hidden node is elevated retransmissions despite a
  strong link.
- **Congestion Prediction + Trend Analysis + Capacity Forecasting**
  (`congestion_capacity.py`) — one `LinearRegression` over a sector's
  historical connected-client load, read at three different horizons
  instead of three near-duplicate services. All units are per-day, not
  per-hour — sector-level load growth and RF degradation realistically
  unfold over days-to-weeks.
- **Hardware Failure Prediction** (`hardware_failure_risk.py`) — ships as
  a transparent heuristic (`model_version="heuristic-v1"`: CPU/temperature
  trend, reboot frequency, last-seen gaps), *not* a trained classifier —
  there's no labeled failure history anywhere, real or synthetic, to
  train one on. `apps/analytics/ml/train_hardware_failure_model.py` is a
  documented, currently-inert scaffold for the real classifier once
  labeled failures exist (it raises `NotImplementedError` explaining
  exactly what's missing).
- **Customer Experience Scoring** (`customer_experience.py`) — same
  explainable weighted-composite shape as health scoring, from a
  subscriber's associated device's RSSI/CCQ/throughput/latency/packet
  loss.

Every service raises `InsufficientDataError` (see `services/features.py`)
rather than fabricating a confident result when there isn't enough
history yet — callers (the Celery tasks) catch it and skip.

**Scheduling**: 3 consolidated Celery Beat tasks (seeded automatically,
same zero-touch pattern as telemetry) — `analytics.run_device_analytics`
(health score + anomaly + interference/hidden-node + hardware risk per
device, every 30 min), `analytics.run_congestion_capacity_forecasts`
(per sector, hourly), `analytics.run_customer_experience_scoring` (per
subscriber, hourly). Trigger all three immediately with
`docker compose exec backend python manage.py recompute_analytics` or
`POST /api/v1/analytics/recompute/` (NOC Engineer role or above).

**API**: `GET /api/v1/analytics/health-scores/`,
`GET /api/v1/analytics/predictions/` (filterable by `prediction_type`,
`device`, `sector`), `GET /api/v1/analytics/rf-events/` (filterable by
`event_type`, `severity`, `resolved`), `PATCH /api/v1/analytics/rf-events/{id}/resolve/`
(RF Engineer role or above), `GET /api/v1/devices/{id}/health-score/latest/`.

**Synthetic data for development/demos**: since there's no live AirControl
feed yet, real telemetry history is essentially empty. `docker compose exec
backend python manage.py generate_synthetic_telemetry --days 14` backfills
realistic-looking history (tagged `source="synthetic"`, easy to purge with
`--clear`) with a few patterns deliberately injected into specific
devices/a sector — interference, hidden-node, hardware risk, congestion —
so every service above can be verified as actually detecting something,
not just running without errors. **Dev/demo only — never run against a
production database.**

## Project layout

```
backend/
  config/            # settings (base/development/production), urls, asgi/wsgi, celery
  apps/
    accounts/        # users, RBAC, JWT, MFA, sessions, login history, Channels JWT middleware
    audit/           # audit log model + shared log_action() service
    gis/             # shared GeoJSON serializer base for PostGIS-backed models
    towers/          # tower sites & sectors
    devices/         # device inventory + AirControl connector
    telemetry/       # partitioned metrics storage, collectors, WebSocket streaming
    analytics/       # health scores, AI predictions, RF events, synthetic data generator
    optimization/    # Digital RF Twin, recommendation engine
    automation/      # approval/execution/rollback workflow, device config push
    dashboard/       # NOC/executive aggregation endpoints
    reports/         # generated operational reports (network health, capacity, etc.)
    notifications/   # in-app + email alerts, signal-driven from other apps
    customers/       # subscribers
    api/             # URL aggregation, health check, OpenAPI schema
docker-compose.yml
```

```
deploy/nginx/nginx.conf     # reverse proxy for the Docker Compose production path
k8s/                        # Kubernetes manifests (assumes managed Postgres/Redis)
docs/                       # architecture, ER diagram, deploy/admin/user guides
docker-compose.prod.yml
```

The React frontend is introduced in its own dedicated phase (see the
phase plan) rather than stubbed out now — every app above is backend-only
(REST + WebSocket APIs).

## Deployment

See [`docs/deploy-guide.md`](docs/deploy-guide.md) for the full
walkthrough of both production paths (Docker Compose and Kubernetes),
[`docs/architecture.md`](docs/architecture.md) for the system diagram,
[`docs/admin-guide.md`](docs/admin-guide.md) for RBAC/credentials/Celery
Beat schedule, and [`docs/user-guide.md`](docs/user-guide.md) for a
by-role API walkthrough (NOC/RF Engineer/Executive).

## What's next

All 6 planned phases are complete. The React frontend (React 19 + Vite +
TypeScript, named in the original tech-stack spec but deliberately kept
out of every backend phase) is the natural next effort once you're ready
to start it.
