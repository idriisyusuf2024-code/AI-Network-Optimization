import { apiClient } from './client'
import type {
  GenerateResponse,
  OptimizationRecommendation,
  RecommendationStatus,
  RecommendationType,
  RFSimulation,
  RiskLevel,
  SimulateRequest,
} from '@/pages/optimizationTypes'

export interface RecommendationFilters {
  recommendation_type?: RecommendationType
  risk_level?: RiskLevel
  status?: RecommendationStatus
  sector?: number
}

export async function fetchRecommendations(filters: RecommendationFilters = {}) {
  const { data, error, response } = await apiClient.GET('/api/v1/optimization/recommendations/', {
    params: { query: filters },
  })
  if (error || !response.ok) {
    throw new Error('Failed to fetch recommendations')
  }
  return data
}

export async function approveRecommendation(id: number): Promise<OptimizationRecommendation> {
  const { data, error, response } = await apiClient.PATCH('/api/v1/optimization/recommendations/{id}/approve/', {
    params: { path: { id } },
  })
  if (error || !response.ok) {
    throw new Error('Failed to approve recommendation')
  }
  return data
}

export async function rejectRecommendation(id: number): Promise<OptimizationRecommendation> {
  const { data, error, response } = await apiClient.PATCH('/api/v1/optimization/recommendations/{id}/reject/', {
    params: { path: { id } },
  })
  if (error || !response.ok) {
    throw new Error('Failed to reject recommendation')
  }
  return data
}

/**
 * `SimulateView`/`GenerateRecommendationsView` are plain `APIView`s with
 * empty schema stubs (see `optimizationTypes.ts`), so these two go
 * through `apiClient` with a manual cast rather than relying on
 * inference.
 */
export async function simulate(request: SimulateRequest): Promise<RFSimulation> {
  const { data, error, response } = await apiClient.POST('/api/v1/optimization/simulate/', {
    body: request as never,
  })
  if (error || !response.ok) {
    throw new Error('Failed to run simulation')
  }
  return data as unknown as RFSimulation
}

export async function generateRecommendations(): Promise<GenerateResponse> {
  const { data, error, response } = await apiClient.POST('/api/v1/optimization/generate/')
  if (error || !response.ok) {
    throw new Error('Failed to trigger recommendation generation')
  }
  return data as unknown as GenerateResponse
}
