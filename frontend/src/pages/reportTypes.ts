import type { components } from '@/api/schema'

/**
 * `ReportViewSet` (list/retrieve) is a real `ReadOnlyModelViewSet` DRF can
 * introspect, so these are the actual generated schema types.
 */
export type Report = components['schemas']['Report']
export type ReportType = components['schemas']['ReportTypeEnum']
export type ReportStatus = components['schemas']['ReportStatusEnum']

export const REPORT_TYPE_LABELS: Record<ReportType, string> = {
  network_health: 'Network Health',
  capacity_planning: 'Capacity Planning',
  optimization_activity: 'Optimization Activity',
  customer_experience: 'Customer Experience',
}

/**
 * `/reports/generate/` is a plain `APIView` with no `serializer_class`
 * for its request body, so drf-spectacular generated an empty stub
 * (`reports_generate_create` has no requestBody). Hand-typed instead,
 * confirmed by reading `apps/reports/serializers.py::GenerateReportSerializer`
 * directly. `period_start`/`period_end` are full ISO datetimes, not dates.
 */
export interface GenerateReportRequest {
  report_type: ReportType
  period_start: string
  period_end: string
}

/**
 * `Report.data` is typed `unknown` in the generated schema (a DRF
 * `JSONField` has no fixed shape) — every generator in
 * `apps/reports/services/generators.py` returns `{rows, summary}`, but
 * the exact row/summary fields differ per `report_type`. Hand-typed
 * below, one pair per type, confirmed by reading that file directly.
 * Note the raw `device__name` key (Django `.values()` double-underscore,
 * same quirk already seen in `dashboardTypes.ts`'s `sector__name`).
 */
export interface NetworkHealthRow {
  device_id: number
  device__name: string
  average_score: number | null
  sample_count: number
}

export interface NetworkHealthSummary {
  device_count: number
  average_score_overall: number | null
  rf_events_by_type: Record<string, number>
  rf_events_by_severity: Record<string, number>
}

export interface CapacityPlanningRow {
  sector_id: number
  sector_name: string
  prediction_type: string
  predicted_value: number
  confidence_score: number
  horizon: string
  computed_at: string
}

export interface CapacityPlanningSummary {
  sector_count: number
  average_confidence: number | null
}

export interface OptimizationActivityRow {
  id: number
  sector_id: number
  recommendation_type: string
  status: string
  risk_level: string
  confidence_score: number
  created_at: string
}

export interface OptimizationActivitySummary {
  recommendations_by_status: Record<string, number>
  recommendations_by_type: Record<string, number>
  automation_jobs_by_status: Record<string, number>
  approval_rate: number | null
}

export interface CustomerExperienceRow {
  subscriber_id: number | null
  subscriber_account_number: string | null
  score: number
  label: string | null
  computed_at: string
}

export interface CustomerExperienceSummary {
  subscriber_count: number
  average_score: number | null
  poor_experience_count: number
}
