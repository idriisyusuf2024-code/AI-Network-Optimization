import { apiClient } from './client'

export interface FaultyDevice {
  device_id: number
  device_name: string
  issue: string
  root_cause: string
  recommendation: string
  severity: 'low' | 'medium' | 'high' | 'critical'
}

/**
 * `POST /api/v1/dashboard/analyze/` is a plain `APIView` with no
 * serializer for drf-spectacular to introspect (its response shape
 * depends on Gemini's structured output, not a Django model) — same
 * hand-typing reason as every other plain-`APIView` endpoint in this
 * project. Confirmed by reading `apps/dashboard/views.py::AnalyzeNetworkView`
 * directly: `{available: true, summary, faulty_devices}` on success,
 * `{available: false, detail}` when Gemini is unconfigured or fails —
 * never a non-2xx status for that case.
 */
export interface NetworkAnalysisResponse {
  available: boolean
  summary?: string
  faulty_devices?: FaultyDevice[]
  detail?: string
}

export async function analyzeNetwork(): Promise<NetworkAnalysisResponse> {
  const { data, error, response } = await apiClient.POST('/api/v1/dashboard/analyze/' as never)
  if (error || !response.ok) {
    throw new Error('Failed to run network analysis')
  }
  return data as unknown as NetworkAnalysisResponse
}
