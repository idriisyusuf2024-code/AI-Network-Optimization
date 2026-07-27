# User Guide

There is no frontend yet (the React app is its own future phase) — this
guide is framed around the REST API by role, with example `curl` calls.
Once the frontend exists, this guide is due for a UI-based rewrite; until
then, the interactive Swagger UI at `/api/v1/schema/swagger-ui/` is the
easiest way to explore and try every endpoint with a real JWT.

## Getting a token

Every role authenticates the same way:
```bash
curl -X POST https://yourdomain.example.com/api/v1/auth/token/ \
  -H "Content-Type: application/json" \
  -d '{"username": "you", "password": "..."}'
# -> {"access": "...", "refresh": "..."}
```
Use the `access` token as `Authorization: Bearer <token>` on every
request below. Access tokens are short-lived (15 min by default,
`JWT_ACCESS_TOKEN_LIFETIME_MINUTES`) — use `POST /api/v1/auth/token/refresh/`
with the `refresh` token rather than re-authenticating every time.

## NOC Engineer — day-to-day

Your job is watching for anything that needs attention right now:

```bash
# The actionable feed: unresolved RF events, high/critical hardware
# risk, failed automation jobs, pending recommendations.
curl https://.../api/v1/dashboard/noc-alerts/ -H "Authorization: Bearer $TOKEN"

# Broad network health snapshot (any role can read this one).
curl https://.../api/v1/dashboard/network-overview/ -H "Authorization: Bearer $TOKEN"

# Your own live alerts (also pushed in real time over ws/notifications/).
curl https://.../api/v1/notifications/?is_read=false -H "Authorization: Bearer $TOKEN"
curl -X PATCH https://.../api/v1/notifications/42/mark-read/ -H "Authorization: Bearer $TOKEN"

# Manual triggers, if something needs to run now instead of waiting for
# its Celery Beat schedule (see docs/admin-guide.md):
curl -X POST https://.../api/v1/telemetry/collect/ -H "Authorization: Bearer $TOKEN"
curl -X POST https://.../api/v1/analytics/recompute/ -H "Authorization: Bearer $TOKEN"
curl -X POST https://.../api/v1/optimization/generate/ -H "Authorization: Bearer $TOKEN"
curl -X POST https://.../api/v1/reports/generate/ -H "Authorization: Bearer $TOKEN" \
  -d '{"report_type": "network_health", "period_start": "2026-07-01T00:00:00Z", "period_end": "2026-07-23T00:00:00Z"}'
```

## RF Engineer — review, simulate, execute

You're the only role that can approve/execute changes to live radios:

```bash
# Review a pending recommendation.
curl https://.../api/v1/optimization/recommendations/?status=pending -H "Authorization: Bearer $TOKEN"
curl -X PATCH https://.../api/v1/optimization/recommendations/7/approve/ -H "Authorization: Bearer $TOKEN"

# Run an ad-hoc "what if" simulation before proposing anything.
curl -X POST https://.../api/v1/optimization/simulate/ -H "Authorization: Bearer $TOKEN" \
  -d '{"sector": 2, "simulation_type": "power_change", "tx_power_dbm": 28}'

# Create + approve + execute a job for an approved recommendation.
# dry_run defaults to true — always verify the planned commands first.
curl -X POST https://.../api/v1/automation/jobs/create/ -H "Authorization: Bearer $TOKEN" \
  -d '{"recommendation": 7, "execution_mode": "manual", "dry_run": true}'
curl -X PATCH https://.../api/v1/automation/jobs/12/approve/ -H "Authorization: Bearer $TOKEN"
curl -X POST https://.../api/v1/automation/jobs/12/execute/ -H "Authorization: Bearer $TOKEN"

# Something went wrong — roll it back.
curl -X POST https://.../api/v1/automation/jobs/12/rollback/ -H "Authorization: Bearer $TOKEN" \
  -d '{"reason": "unexpected coverage drop"}'

# The interactive network map + coverage overlay + interference heatmap.
curl https://.../api/v1/gis/network-map/ -H "Authorization: Bearer $TOKEN"
curl https://.../api/v1/gis/coverage/?tower_site=3 -H "Authorization: Bearer $TOKEN"
curl "https://.../api/v1/gis/interference-heatmap/?hours=24" -H "Authorization: Bearer $TOKEN"
```

Every execution is safety-checked regardless of who triggers it — see
[`admin-guide.md`](admin-guide.md#the-automatic-execution-safety-gate)
for what "dry run," "drift detection," and "automatic rollback" actually
mean.

## Executive — the high-level view

```bash
curl https://.../api/v1/dashboard/executive-summary/ -H "Authorization: Bearer $TOKEN"
# -> total subscribers, network-wide average health/customer-experience
#    scores, top-5 highest-risk sectors, 30-day recommendation approval rate

curl -X POST https://.../api/v1/reports/generate/ -H "Authorization: Bearer $TOKEN" \
  -d '{"report_type": "optimization_activity", "period_start": "...", "period_end": "..."}'
curl https://.../api/v1/reports/9/ -H "Authorization: Bearer $TOKEN"      # JSON
curl https://.../api/v1/reports/9/csv/ -H "Authorization: Bearer $TOKEN"  # CSV export
```

## Everyone

Any authenticated role can read (not write) most operational resources —
towers, sectors, devices, customers, telemetry, health scores,
predictions, RF events — and can see their own notifications and login
history (`GET /api/v1/login-history/`, `GET /api/v1/sessions/`).
