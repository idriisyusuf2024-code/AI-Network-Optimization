import { apiClient } from './client'
import type { components } from './schema'

export type Device = components['schemas']['Device']
export type DeviceRole = components['schemas']['DeviceRoleEnum']
export type DeviceHardwareModel = components['schemas']['HardwareModelEnum']
export type DeviceStatus = components['schemas']['Status4d5Enum']

export interface DeviceFilters {
  status?: DeviceStatus
  hardware_model?: DeviceHardwareModel
  role?: DeviceRole
  sector?: number
  search?: string
}

export interface DeviceInput {
  name: string
  sector?: number | null
  hardware_model?: DeviceHardwareModel
  role?: DeviceRole
  mac_address?: string | null
  ip_address?: string | null
  status?: DeviceStatus
}

export async function fetchDevices(filters: DeviceFilters = {}) {
  const { data, error, response } = await apiClient.GET('/api/v1/devices/', {
    params: { query: filters },
  })
  if (error || !response.ok) {
    throw new Error('Failed to fetch devices')
  }
  return data
}

/**
 * `devices_create`'s generated requestBody type is the full (readonly-field-
 * including) `Device` response schema instead of a proper write serializer —
 * drf-spectacular reusing the ModelSerializer's read shape for POST, same
 * mistyped-stub issue documented for `createJob` in `api/automation.ts`.
 * Cast rather than hand-rolling the whole response type (which IS correct).
 */
export async function createDevice(body: DeviceInput): Promise<Device> {
  const { data, error, response } = await apiClient.POST('/api/v1/devices/', {
    body: body as never,
  })
  if (error || !response.ok) {
    throw new Error('Failed to create device')
  }
  return data as unknown as Device
}

export async function updateDevice(id: number, body: Partial<DeviceInput>): Promise<Device> {
  const { data, error, response } = await apiClient.PATCH('/api/v1/devices/{id}/', {
    params: { path: { id } },
    body,
  })
  if (error || !response.ok) {
    throw new Error('Failed to update device')
  }
  return data
}

export async function deleteDevice(id: number): Promise<void> {
  const { error, response } = await apiClient.DELETE('/api/v1/devices/{id}/', {
    params: { path: { id } },
  })
  if (error || !response.ok) {
    throw new Error('Failed to delete device')
  }
}
