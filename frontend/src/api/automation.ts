import { apiClient } from './client'
import type { AutomationJob, CreateJobRequest, ExecutionMode, JobStatus, RollbackRequest } from '@/pages/automationTypes'

export interface JobFilters {
  status?: JobStatus
  execution_mode?: ExecutionMode
  dry_run?: boolean
  recommendation?: number
}

export async function fetchJobs(filters: JobFilters = {}) {
  const { data, error, response } = await apiClient.GET('/api/v1/automation/jobs/', {
    params: { query: filters },
  })
  if (error || !response.ok) {
    throw new Error('Failed to fetch automation jobs')
  }
  return data
}

/**
 * `create_job`/`rollback` are mistyped stubs (see `automationTypes.ts`),
 * so their request bodies are cast rather than inferred; response types
 * reuse the real generated `AutomationJob` schema since that part is
 * accurate.
 */
export async function createJob(request: CreateJobRequest): Promise<AutomationJob> {
  const { data, error, response } = await apiClient.POST('/api/v1/automation/jobs/create/', {
    body: request as never,
  })
  if (error || !response.ok) {
    throw new Error('Failed to create automation job')
  }
  return data as unknown as AutomationJob
}

export async function approveJob(id: number): Promise<AutomationJob> {
  const { data, error, response } = await apiClient.PATCH('/api/v1/automation/jobs/{id}/approve/', {
    params: { path: { id } },
  })
  if (error || !response.ok) {
    throw new Error('Failed to approve automation job')
  }
  return data
}

export async function executeJob(id: number): Promise<AutomationJob> {
  const { data, error, response } = await apiClient.POST('/api/v1/automation/jobs/{id}/execute/', {
    params: { path: { id } },
  })
  if (error || !response.ok) {
    throw new Error('Failed to execute automation job')
  }
  return data
}

export async function rollbackJob(id: number, request: RollbackRequest = {}): Promise<AutomationJob> {
  const { data, error, response } = await apiClient.POST('/api/v1/automation/jobs/{id}/rollback/', {
    params: { path: { id } },
    body: request as never,
  })
  if (error || !response.ok) {
    throw new Error('Failed to roll back automation job')
  }
  return data as unknown as AutomationJob
}
