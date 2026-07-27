# Deploy Guide

Two independent production paths exist — pick one, don't run both at
once (they both put something in front of the backend on port 80/443):

- **Docker Compose** (`docker-compose.prod.yml`) — a self-contained
  single-host stack, including local Postgres/Redis containers and an
  nginx container. Good for a single VM or a small deployment.
- **Kubernetes** (`k8s/`) — assumes a managed Postgres/Redis (matching
  how most real K8s deployments handle stateful services) and a
  Kubernetes `Ingress` instead of the nginx container.

Both share the same production Docker image
(`docker build --target production ./backend`,
`backend/Dockerfile`) and the same environment variables.

## The WSGI → ASGI fix this phase made

Every prior phase only ran against `docker-compose.yml`'s dev target
(`manage.py runserver`, which is ASGI-aware via Channels/Daphne
automatically). The `production` Dockerfile stage previously ran
`gunicorn config.wsgi:application` — plain WSGI, which would have
**silently broken every WebSocket route** (`/ws/telemetry/`,
`/ws/notifications/`) the moment this was actually deployed, since only
`config.asgi:application` wires up `JWTAuthMiddleware` and the Channels
`URLRouter`. It now runs Gunicorn (per the original tech-stack spec)
with `uvicorn.workers.UvicornWorker` against the ASGI app — Gunicorn's
mature process management, real ASGI protocol support. **Verify this
specifically after any future change here** — see
[Verification](#verification) below.

## Docker Compose production path

1. Copy the env template and fill in real values:
   ```bash
   cp backend/.env.production.example backend/.env.production
   ```
   At minimum set `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`,
   `POSTGRES_PASSWORD`, `CORS_ALLOWED_ORIGINS`/`FRONTEND_URL`, and SMTP
   credentials (production uses real SMTP, not the dev console backend).

2. Build and start:
   ```bash
   docker compose -f docker-compose.prod.yml up --build -d
   ```
   `backend/entrypoint.sh` runs `collectstatic --noinput` on every
   container start (idempotent, safe to rerun) before starting Gunicorn;
   whitenoise then serves those files directly from the Django process —
   nginx doesn't need a shared static volume.

3. **Migrations are a deliberate manual step** — never auto-run at
   container start (would race across the multi-replica case; kept
   consistent with every prior phase's convention):
   ```bash
   docker compose -f docker-compose.prod.yml exec backend python manage.py migrate
   ```

4. Create a superuser:
   ```bash
   docker compose -f docker-compose.prod.yml exec backend python manage.py createsuperuser
   ```

5. Verify: `curl http://localhost/api/v1/health/ready/` should return
   `{"status": "ready", ...}`.

## Kubernetes path

Assumes an existing cluster with an ingress-nginx controller and
cert-manager already installed, and a managed Postgres/Redis you already
have connection details for.

1. Build and push the image to your own registry:
   ```bash
   docker build --target production -t your-registry.example.com/awnos-backend:latest ./backend
   docker push your-registry.example.com/awnos-backend:latest
   ```

2. Edit `k8s/configmap.yaml` (hostnames, managed DB/Redis endpoints) and
   copy `k8s/secret.yaml.example` → `k8s/secret.yaml`, filling in real
   values. **Never commit `k8s/secret.yaml`.**

3. Apply, in order:
   ```bash
   kubectl apply -f k8s/configmap.yaml
   kubectl apply -f k8s/secret.yaml
   kubectl apply -f k8s/migrate-job.yaml
   kubectl wait --for=condition=complete job/awnos-migrate
   kubectl apply -f k8s/deployment-backend.yaml
   kubectl apply -f k8s/service-backend.yaml
   kubectl apply -f k8s/ingress.yaml
   kubectl apply -f k8s/deployment-celery-worker.yaml
   kubectl apply -f k8s/deployment-celery-beat.yaml
   ```
   Re-running `migrate-job.yaml` on a later deploy: `kubectl delete job
   awnos-migrate --ignore-not-found` first (Job names must be unique per
   run).

4. **`awnos-celery-beat` must stay at exactly 1 replica** — see
   [`admin-guide.md`](admin-guide.md#celery-beat-schedule). Don't attach
   an HPA to it.

5. Verify:
   ```bash
   kubectl get pods
   kubectl logs -l app=awnos-backend --tail=50
   ```

## Nginx

`deploy/nginx/nginx.conf` reverse-proxies everything to the backend
upstream. The one detail that matters: `/ws/` gets the `Upgrade`/
`Connection` headers forwarded and a long `proxy_read_timeout` (WebSocket
connections are long-lived; the default nginx timeout would silently
drop them). TLS is commented out by default — bring your own certificate
(mount into the container, uncomment the `443` server block) since
provisioning depends on where this actually runs. On Kubernetes, the
`Ingress` (`k8s/ingress.yaml`) replaces this container entirely — it
already carries the equivalent WebSocket timeout annotations for
ingress-nginx.

## Backups

Postgres (works identically whether self-hosted in Compose or managed):
```bash
# Backup
docker compose -f docker-compose.prod.yml exec db pg_dump -U awnos -Fc awnos > backup.dump

# Restore (to a fresh, empty database)
docker compose -f docker-compose.prod.yml exec -T db pg_restore -U awnos -d awnos --clean < backup.dump
```
`TelemetryReading` is range-partitioned by month — `pg_dump`/`pg_restore`
handle partitioned tables transparently, no special flags needed.

## The one gotcha that actually carries into production

**Celery workers don't autoreload — restart `celery-worker`/`celery-beat`
after any deploy that touches task code**, in either path:
```bash
# Docker Compose
docker compose -f docker-compose.prod.yml restart celery-worker celery-beat

# Kubernetes — a new image tag triggers a real rolling restart automatically;
# redeploying the *same* tag with changed task code does not, since K8s
# only restarts pods on a spec change:
kubectl rollout restart deployment/awnos-celery-worker deployment/awnos-celery-beat
```
(The other gotcha from earlier phases — Django's `runserver` autoreload
thread getting stuck — is dev-only and doesn't apply here; production
never runs `runserver`.)

## Two more gotchas found during live Docker Compose verification

- **nginx caches the backend container's IP at startup.** `docker compose
  up --build backend` recreates the container with a new IP; nginx keeps
  proxying to the dead one and every request 502s until nginx is
  restarted. `deploy/nginx/nginx.conf` now uses Docker's embedded DNS
  resolver (`resolver 127.0.0.11 valid=10s;`) with a variable in
  `proxy_pass` instead of a static `upstream` block, so nginx re-resolves
  automatically — but if you ever see a sudden wave of 502s right after a
  backend redeploy, `docker compose -f docker-compose.prod.yml restart nginx`
  is the immediate fix. Not an issue on the Kubernetes path — a Service's
  ClusterIP is stable across pod recreation.
- **`DB_SSLMODE=require` breaks the bundled `postgis/postgis` container**
  (no SSL configured on it), even though it's the right, safe value for a
  real managed Postgres. The Docker Compose template defaults to
  `DB_SSLMODE=prefer` (upgrades opportunistically, works either way) for
  exactly this reason; the Kubernetes `configmap.yaml` keeps `require`
  since that path assumes a real managed Postgres — relax it if yours
  doesn't have SSL enabled.

## Verification

After any deploy, at minimum:
1. `GET /api/v1/health/live/` → `200` (process is up).
2. `GET /api/v1/health/ready/` → `200` (DB + Redis reachable).
3. Open a real WebSocket to `/ws/notifications/?token=<JWT>` **through
   nginx/the Ingress**, not directly to the backend container/pod —
   confirms the Gunicorn+Uvicorn ASGI setup and the reverse-proxy's
   `Upgrade` header handling both actually work end-to-end.
4. Trigger one Celery Beat-scheduled task manually and confirm it still
   runs after a fresh deploy (catches the "forgot to restart the worker"
   mistake immediately rather than silently running stale code).
