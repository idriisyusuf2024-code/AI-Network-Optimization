from rest_framework.routers import DefaultRouter

from apps.towers.views import SectorViewSet, TowerSiteViewSet

router = DefaultRouter()
router.register("tower-sites", TowerSiteViewSet, basename="tower-site")
router.register("sectors", SectorViewSet, basename="sector")

urlpatterns = router.urls
