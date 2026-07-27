import type { components } from '@/api/schema'

/**
 * `OptimizationRecommendationViewSet`/`RFSimulation` are real
 * `ModelSerializer`s DRF can introspect, so — unlike every prior
 * hand-typed contract in this project — these are the actual generated
 * schema types, not hand-rolled guesses.
 */
export type RFSimulation = components['schemas']['RFSimulation']
export type OptimizationRecommendation = components['schemas']['OptimizationRecommendation']
export type RecommendationType = components['schemas']['RecommendationTypeEnum']
export type RiskLevel = components['schemas']['RiskLevelEnum']
export type RecommendationStatus = components['schemas']['OptimizationRecommendationStatusEnum']
export type SimulationType = components['schemas']['SimulationTypeEnum']

/**
 * `RFSimulation.simulated_results` is a JSONField — DRF can't introspect
 * its contents beyond "it's JSON" (generated as `unknown`). Shape
 * confirmed by reading `apps/optimization/services/rf_simulation.py::_simulate()`
 * directly.
 */
export interface SimulatedResults {
  baseline_coverage_radius_km: number
  candidate_coverage_radius_km: number
  subscribers_gained_count: number
  subscribers_lost_count: number
  subscribers_gained: number[]
  subscribers_lost: number[]
  baselinechannel_overlap_ratio: number
  candidatechannel_overlap_ratio: number
  estimated_interference_reduction_percent: number
  estimated_throughput_improvement_percent: number
  baseline_throughput_mbps_estimate: number
  candidate_throughput_mbps_estimate: number
}

/**
 * `current_values`/`recommended_values`/`expected_improvement`/
 * `risk_factors`/`rollback_plan` are also JSONFields, but their exact
 * keys vary per `recommendation_type` (6 different generators, `apps/
 * optimization/services/recommendations.py`) — rendered generically as
 * key/value pairs rather than over-specifying every generator's shape.
 */
export type RecommendationJsonField = Record<string, unknown>

/**
 * `SimulateView`/`GenerateRecommendationsView` are plain `APIView`s, so
 * these are hand-typed — same reason as every gis/dashboard contract.
 * Confirmed by reading `apps/optimization/views.py` directly.
 */
export interface SimulateRequest {
  sector: number
  simulation_type: SimulationType
  tx_power_dbm?: number
  center_frequency_mhz?: number
  channel_width_mhz?: number
}

export interface GenerateResponse {
  task_id: string
}
