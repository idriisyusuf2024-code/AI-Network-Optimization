from rest_framework.routers import DefaultRouter

from apps.automation.views import AutomationJobViewSet

router = DefaultRouter()
router.register("automation/jobs", AutomationJobViewSet, basename="automation-job")

urlpatterns = router.urls
