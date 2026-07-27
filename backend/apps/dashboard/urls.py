from django.urls import path

from apps.dashboard.views import AnalyzeNetworkView, ExecutiveSummaryView, NetworkOverviewView, NOCAlertsView

urlpatterns = [
    path("dashboard/network-overview/", NetworkOverviewView.as_view(), name="dashboard-network-overview"),
    path("dashboard/executive-summary/", ExecutiveSummaryView.as_view(), name="dashboard-executive-summary"),
    path("dashboard/noc-alerts/", NOCAlertsView.as_view(), name="dashboard-noc-alerts"),
    path("dashboard/analyze/", AnalyzeNetworkView.as_view(), name="dashboard-analyze"),
]
