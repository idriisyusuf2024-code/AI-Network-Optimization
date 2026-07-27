FROM python:3.13-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
        libpq-dev \
        gdal-bin \
        libgdal-dev \
        libgeos-dev \
        libproj-dev \
        gettext \
        curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements/ requirements/

FROM base AS development
RUN pip install -r requirements/development.txt
COPY . .
EXPOSE 8000
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]

FROM base AS production
RUN pip install -r requirements/production.txt
COPY . .

# config.asgi:application (not wsgi) is required — it's what wires up
# JWTAuthMiddleware and the Channels URLRouter (telemetry + notifications
# WebSocket routes). Gunicorn stays as the process manager (per the
# original tech-stack spec) but runs uvicorn's ASGI worker class.
RUN chmod +x entrypoint.sh \
    && useradd --create-home --shell /bin/bash appuser \
    && chown -R appuser:appuser /app
USER appuser

ENTRYPOINT ["./entrypoint.sh"]
EXPOSE 8000
CMD []
