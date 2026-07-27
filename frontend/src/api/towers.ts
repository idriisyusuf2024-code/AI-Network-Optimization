import { apiClient } from './client'

export async function fetchSectors() {
  const { data, error, response } = await apiClient.GET('/api/v1/sectors/')
  if (error || !response.ok) {
    throw new Error('Failed to fetch sectors')
  }
  return data
}
