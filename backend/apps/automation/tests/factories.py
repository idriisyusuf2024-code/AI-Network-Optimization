import factory
from factory.django import DjangoModelFactory

from apps.automation.models import AutomationJob, ExecutionMode, JobStatus
from apps.optimization.models import RecommendationStatus
from apps.optimization.tests.factories import OptimizationRecommendationFactory


class ApprovedRecommendationFactory(OptimizationRecommendationFactory):
    status = RecommendationStatus.APPROVED


class AutomationJobFactory(DjangoModelFactory):
    class Meta:
        model = AutomationJob

    recommendation = factory.SubFactory(ApprovedRecommendationFactory)
    execution_mode = ExecutionMode.MANUAL
    status = JobStatus.PENDING_APPROVAL
    dry_run = True
