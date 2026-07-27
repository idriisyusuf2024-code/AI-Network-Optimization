#!/bin/sh
# Production entrypoint shared by the backend, celery-worker, and
# celery-beat services (all built from the same `production` image).
# Migrations are deliberately NOT run here — that stays a manual,
# once-per-deploy step (or a Kubernetes Job, see k8s/migrate-job.yaml) so
# it never races across multiple replicas starting at once.
set -e

python manage.py collectstatic --noinput

if [ "$#" -eq 0 ]; then
  exec gunicorn config.asgi:application \
    -k uvicorn.workers.UvicornWorker \
    --bind 0.0.0.0:8000 \
    --workers "${GUNICORN_WORKERS:-4}" \
    --timeout "${GUNICORN_TIMEOUT:-30}"
else
  exec "$@"
fi
