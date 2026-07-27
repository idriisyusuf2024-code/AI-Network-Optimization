import factory
from django.utils import timezone
from factory.django import DjangoModelFactory

from apps.reports.models import Report, ReportStatus, ReportType


class ReportFactory(DjangoModelFactory):
    class Meta:
        model = Report

    report_type = ReportType.NETWORK_HEALTH
    status = ReportStatus.PENDING
    period_start = factory.LazyFunction(lambda: timezone.now() - timezone.timedelta(days=7))
    period_end = factory.LazyFunction(timezone.now)
    data = factory.LazyFunction(dict)
