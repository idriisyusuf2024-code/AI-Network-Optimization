from django.urls import path
from rest_framework.routers import DefaultRouter

from apps.optimization.views import GenerateRecommendationsView, OptimizationRecommendationViewSet, SimulateView

router = DefaultRouter()
router.register(
    "optimization/recommendations", OptimizationRecommendationViewSet, basename="optimization-recommendation"
)

urlpatterns = [
    path("optimization/simulate/", SimulateView.as_view(), name="optimization-simulate"),
    path("optimization/generate/", GenerateRecommendationsView.as_view(), name="optimization-generate"),
] + router.urls
