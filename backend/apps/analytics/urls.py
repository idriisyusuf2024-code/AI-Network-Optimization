from django.urls import path
from rest_framework.routers import DefaultRouter

from apps.analytics.views import (
    AIPredictionListView,
    AnalyticsRecomputeView,
    HealthScoreListView,
    RFEventViewSet,
)

router = DefaultRouter()
router.register("analytics/rf-events", RFEventViewSet, basename="rf-event")

urlpatterns = [
    path("analytics/health-scores/", HealthScoreListView.as_view(), name="health-score-list"),
    path("analytics/predictions/", AIPredictionListView.as_view(), name="ai-prediction-list"),
    path("analytics/recompute/", AnalyticsRecomputeView.as_view(), name="analytics-recompute"),
] + router.urls
