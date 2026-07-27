import type { components } from '@/api/schema'

/**
 * `AutomationJobViewSet`'s `list`/`retrieve` use a real `ModelSerializer`
 * DRF can introspect, so these are the actual generated schema types.
 */
export type AutomationJob = components['schemas']['AutomationJob']
export type ExecutionMode = components['schemas']['ExecutionModeEnum']
export type JobStatus = components['schemas']['AutomationJobStatusEnum']

/**
 * `create_job`/`rollback` are custom `@action` methods drf-spectacular
 * mistyped — their request bodies were generated as the read-only
 * `AutomationJob` response schema instead of the real writable input,
 * because it fell back to the viewset's default `serializer_class`
 * rather than introspecting `CreateJobSerializer`/raw `request.data`
 * usage. Hand-typed instead, confirmed by reading
 * `apps/automation/serializers.py::CreateJobSerializer` and
 * `apps/automation/views.py::AutomationJobViewSet.rollback` directly.
 * `approve`/`execute` need no request body at all.
 */
export interface CreateJobRequest {
  recommendation: number
  execution_mode?: ExecutionMode
  dry_run?: boolean
  scheduled_for?: string | null
}

export interface RollbackRequest {
  reason?: string
}

/** `AutomationJob.result` is a JSONField DRF can't introspect beyond
 * "it's JSON" — shape varies (dry-run plan vs. real push output vs.
 * error), rendered generically as key/value pairs. */
export type AutomationJobResult = Record<string, unknown>
