import type { ExecutiveSummary, NetworkOverview, NOCAlerts } from '@/pages/dashboardTypes'
import { apiClient } from './client'

export async function fetchNetworkOverview(): Promise<NetworkOverview> {
  const { data, error, response } = await apiClient.GET('/api/v1/dashboard/network-overview/')
  if (error || !response.ok) {
    throw new Error('Failed to fetch network overview')
  }
  return data as unknown as NetworkOverview
}

export async function fetchExecutiveSummary(): Promise<ExecutiveSummary> {
  const { data, error, response } = await apiClient.GET('/api/v1/dashboard/executive-summary/')
  if (error || !response.ok) {
    throw new Error('Failed to fetch executive summary')
  }
  return data as unknown as ExecutiveSummary
}

export async function fetchNocAlerts(): Promise<NOCAlerts> {
  const { data, error, response } = await apiClient.GET('/api/v1/dashboard/noc-alerts/')
  if (error || !response.ok) {
    throw new Error('Failed to fetch NOC alerts')
  }
  return data as unknown as NOCAlerts
}
