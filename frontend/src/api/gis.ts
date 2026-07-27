import type { CoverageResponse, HeatmapResponse, NetworkMapResponse } from '@/pages/gisTypes'
import { apiClient } from './client'

export async function fetchNetworkMap(): Promise<NetworkMapResponse> {
  const { data, error, response } = await apiClient.GET('/api/v1/gis/network-map/')
  if (error || !response.ok) {
    throw new Error('Failed to fetch network map')
  }
  return data as unknown as NetworkMapResponse
}

export async function fetchCoverage(): Promise<CoverageResponse> {
  const { data, error, response } = await apiClient.GET('/api/v1/gis/coverage/')
  if (error || !response.ok) {
    throw new Error('Failed to fetch coverage')
  }
  return data as unknown as CoverageResponse
}

export async function fetchInterferenceHeatmap(hours: number): Promise<HeatmapResponse> {
  const { data, error, response } = await apiClient.GET('/api/v1/gis/interference-heatmap/', {
    params: { query: { hours } as never },
  })
  if (error || !response.ok) {
    throw new Error('Failed to fetch interference heatmap')
  }
  return data as unknown as HeatmapResponse
}
