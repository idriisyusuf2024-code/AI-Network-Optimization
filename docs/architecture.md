# AWNOS Architecture

AWNOS (AI-Powered Autonomous Wireless Network Optimization Platform) is a
Django/DRF/Channels backend built across 6 phases into 14 apps. This
document covers the deployment topology and the internal data flow
across those apps. See [`er-diagram.md`](er-diagram.md) for the data
model and [`deploy-guide.md`](deploy-guide.md) for how to actually stand
this up.

## Deployment topology

```mermaid
flowchart TB
    subgraph edge["Edge"]
        nginx["Nginx (Docker Compose)\nor Ingress (Kubernetes)"]
    end

    subgraph app["Application tier — horizontally scalable"]
        backend["Gunicorn + Uvicorn worker\n(config.asgi:application)\nDjango + DRF + Channels"]
    end

    subgraph workers["Background processing"]
        celeryworker["Celery worker(s)\nscalable"]
        celerybeat["Celery beat\npinned to 1 replica"]
    end

    subgraph data["Data tier"]
        postgres[("PostgreSQL + PostGIS")]
        redis[("Redis\ncache + Channels layer + Celery broker")]
    end

    subgraph external["External systems"]
        aircontrol["Ubiquiti AirControl NMS"]
        devices["AirMax radios\n(SSH / SNMP)"]
        smtp["SMTP"]
        sentry["Sentry (optional)"]
    end

    client["Browser / API client\n(REST + WebSocket)"] --> nginx
    nginx --> backend
    backend <--> postgres
    backend <--> redis
    backend --> smtp
    backend -.->|"if SENTRY_DSN set"| sentry

    celeryworker <--> redis
    celeryworker <--> postgres
    celerybeat --> redis

    backend -->|"inventory + bulk telemetry"| aircontrol
    celeryworker -->|"SNMP/SSH fallback collection\n+ config push (automation)"| devices
    aircontrol -.-> devices
```

Every app process (`backend`, `celery-worker`, `celery-beat`) is built
from the same `production` Docker image
(`backend/Dockerfile`) — `backend/entrypoint.sh` decides what to actually
run based on the command it's given, so there's exactly one image to
build and push. `celery-beat` is hard-pinned to a single replica:
running it twice double-schedules every periodic task in the system (see
[`admin-guide.md`](admin-guide.md#celery-beat-schedule)).

Postgres/Redis are shown as containers in the Docker Compose production
path; the Kubernetes manifests in `k8s/` instead assume managed
equivalents (RDS-style Postgres, managed Redis) — see
[`deploy-guide.md`](deploy-guide.md) for both paths.

## Internal data flow

```mermaid
flowchart LR
    subgraph phase1["Foundation"]
        accounts["accounts\nRBAC / JWT / MFA"]
        towers["towers\nTowerSite / Sector"]
        devicesapp["devices\nDevice + AirControl sync"]
        customers["customers\nSubscriber"]
    end

    subgraph phase2["Telemetry"]
        telemetry["telemetry\nTelemetryReading\n(partitioned)"]
    end

    subgraph phase3["AI Analytics"]
        analytics["analytics\nHealthScore\nAIPrediction\nRFEvent"]
    end

    subgraph phase4["Optimization"]
        optimization["optimization\nRFSimulation\nOptimizationRecommendation"]
        automation["automation\nAutomationJob\n(approve/execute/rollback)"]
    end

    subgraph phase5["Presentation"]
        dashboard["dashboard\naggregation"]
        reports["reports\ngenerated reports"]
        notifications["notifications\nalerts"]
        gis["gis\nmap / coverage / heatmap"]
    end

    devicesapp -->|collects from| telemetry
    telemetry -->|"feature extraction\n(features.py)"| analytics
    analytics -->|"health/risk/RF events\nfeed recommendation generators"| optimization
    optimization -->|"approved recommendations"| automation
    automation -->|"pushes config to"| devicesapp

    analytics -.->|RFEvent / high-risk AIPrediction| notifications
    optimization -.->|pending recommendation| notifications
    automation -.->|pending approval / failed job| notifications

    telemetry --> dashboard
    analytics --> dashboard
    optimization --> dashboard
    automation --> dashboard

    analytics --> reports
    optimization --> reports
    automation --> reports

    towers --> gis
    devicesapp --> gis
    customers --> gis
    optimization -.->|"coverage radius"| gis
```

Every heuristic/ML output stores an explicit `model_version` (e.g.
`"heuristic-v1"`, `"linreg-v1"`) and either a `confidence_score` or raises
an "insufficient data" exception — nothing in `analytics`/`optimization`
fabricates a confident-looking result from too little history. See the
per-app docstrings in `apps/analytics/services/` and
`apps/optimization/services/rf_simulation.py` for the specifics.

## Real-time channels

Two WebSocket routes, both behind `apps/accounts/middleware.py`'s
`JWTAuthMiddleware` (token passed as `?token=`, not cookie/session-based):

- `ws/telemetry/` — opt-in subscribe per device/sector
  (`{"action": "subscribe", "device_id": N}`), pushes new
  `TelemetryReading` rows to subscribed clients only (no global firehose
  — see `apps/telemetry/consumers.py`).
- `ws/notifications/` — auto-joins the connecting user's own group on
  connect (nothing to subscribe to — it's implicitly "my own alerts"),
  pushes `Notification` rows as `apps/notifications/signals.py` creates
  them (see `apps/notifications/consumers.py`).

Both are backed by the same Redis-based Channels layer
(`channels_redis.core.RedisChannelLayer`) that also serves as the Celery
broker/result backend — one Redis instance, three roles (cache, Channels
layer, Celery broker).
