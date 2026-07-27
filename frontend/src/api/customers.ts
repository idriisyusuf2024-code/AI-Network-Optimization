import { apiClient } from './client'
import type { components } from './schema'

export type Subscriber = components['schemas']['Subscriber']
export type SubscriberStatus = components['schemas']['SubscriberStatusEnum']

export interface SubscriberFilters {
  status?: SubscriberStatus
  sector?: number
  search?: string
}

export interface SubscriberInput {
  account_number: string
  full_name: string
  email?: string
  phone_number?: string
  service_address?: string
  sector?: number | null
  device?: number | null
  plan_name?: string
  status?: SubscriberStatus
  installed_at?: string | null
}

export async function fetchSubscribers(filters: SubscriberFilters = {}) {
  const { data, error, response } = await apiClient.GET('/api/v1/subscribers/', {
    params: { query: filters },
  })
  if (error || !response.ok) {
    throw new Error('Failed to fetch subscribers')
  }
  return data
}

/**
 * `subscribers_create`'s generated requestBody type is the full `Subscriber`
 * response schema instead of a proper write serializer — same mistyped-stub
 * issue as `createDevice` in `api/devices.ts`. Cast rather than hand-rolling
 * the whole response type (which IS correct).
 */
export async function createSubscriber(body: SubscriberInput): Promise<Subscriber> {
  const { data, error, response } = await apiClient.POST('/api/v1/subscribers/', {
    body: body as never,
  })
  if (error || !response.ok) {
    throw new Error('Failed to create subscriber')
  }
  return data as unknown as Subscriber
}

export async function updateSubscriber(id: number, body: Partial<SubscriberInput>): Promise<Subscriber> {
  const { data, error, response } = await apiClient.PATCH('/api/v1/subscribers/{id}/', {
    params: { path: { id } },
    body,
  })
  if (error || !response.ok) {
    throw new Error('Failed to update subscriber')
  }
  return data
}

export async function deleteSubscriber(id: number): Promise<void> {
  const { error, response } = await apiClient.DELETE('/api/v1/subscribers/{id}/', {
    params: { path: { id } },
  })
  if (error || !response.ok) {
    throw new Error('Failed to delete subscriber')
  }
}
