import factory
from factory.django import DjangoModelFactory

from apps.optimization.models import OptimizationRecommendation, RecommendationType, RFSimulation, RiskLevel, SimulationType
from apps.towers.tests.factories import SectorFactory


class RFSimulationFactory(DjangoModelFactory):
    class Meta:
        model = RFSimulation

    sector = factory.SubFactory(SectorFactory)
    simulation_type = SimulationType.COVERAGE
    input_parameters = factory.LazyFunction(dict)
    baseline_snapshot = factory.LazyFunction(dict)
    simulated_results = factory.LazyFunction(dict)
    confidence_score = 0.9


class OptimizationRecommendationFactory(DjangoModelFactory):
    class Meta:
        model = OptimizationRecommendation

    sector = factory.SubFactory(SectorFactory)
    simulation = factory.SubFactory(RFSimulationFactory)
    recommendation_type = RecommendationType.TX_POWER
    current_values = factory.LazyFunction(dict)
    recommended_values = factory.LazyFunction(dict)
    expected_improvement = factory.LazyFunction(dict)
    confidence_score = 0.9
    risk_level = RiskLevel.LOW
    risk_factors = factory.LazyFunction(dict)
    rollback_plan = factory.LazyFunction(dict)
