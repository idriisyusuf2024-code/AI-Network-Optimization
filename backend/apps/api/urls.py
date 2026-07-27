from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView

from apps.accounts.urls import auth_urlpatterns
from apps.accounts.urls import router as accounts_router
from apps.api.views import HealthCheckView, LivenessView, ReadinessView

urlpatterns = [
    path("health/", HealthCheckView.as_view(), name="health-check"),
    path("health/live/", LivenessView.as_view(), name="health-live"),
    path("health/ready/", ReadinessView.as_view(), name="health-ready"),
    path("schema/", SpectacularAPIView.as_view(), name="schema"),
    path("schema/swagger-ui/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
    path("schema/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    path("auth/", include(auth_urlpatterns)),
    path("", include(accounts_router.urls)),
    path("", include("apps.towers.urls")),
    path("", include("apps.devices.urls")),
    path("", include("apps.telemetry.urls")),
    path("", include("apps.analytics.urls")),
    path("", include("apps.optimization.urls")),
    path("", include("apps.automation.urls")),
    path("", include("apps.gis.urls")),
    path("", include("apps.dashboard.urls")),
    path("", include("apps.reports.urls")),
    path("", include("apps.notifications.urls")),
    path("", include("apps.customers.urls")),
    path("", include("apps.audit.urls")),
]
