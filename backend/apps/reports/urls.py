from django.urls import path
from rest_framework.routers import DefaultRouter

from apps.reports.views import GenerateReportView, ReportViewSet

router = DefaultRouter()
router.register("reports", ReportViewSet, basename="report")

urlpatterns = [
    path("reports/generate/", GenerateReportView.as_view(), name="reports-generate"),
    *router.urls,
]
