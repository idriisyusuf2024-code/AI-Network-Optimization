/**
 * Hand-typed, same reason as `src/auth/types.ts`: `NetworkOverviewView`
 * is a plain `APIView` (`apps/dashboard/views.py`) with no `serializer_class`
 * DRF can introspect, so the OpenAPI schema — and therefore
 * `openapi-typescript`'s codegen — has no idea what it returns. Shape
 * confirmed by reading `apps/dashboard/services.py::network_overview()`.
 */
export interface NetworkOverview {
  towers_by_status: Record<string, number>
  sectors_by_status: Record<string, number>
  devices_by_status: Record<string, number>
  subscribers_by_status: Record<string, number>
  average_health_score: number | null
  unresolved_rf_events_by_severity: Record<string, number>
  pending_recommendations_count: number
  pending_automation_jobs_count: number
  failed_automation_jobs_count: number
}

/**
 * Same reason as `NetworkOverview` above: `ExecutiveSummaryView` is a
 * plain `APIView` too. Shape confirmed by reading
 * `apps/dashboard/services.py::executive_summary()` directly — note
 * `sector__name` is the raw double-underscore key Django's `.values()`
 * produces, not renamed on the backend.
 */
export interface TopRiskSector {
  sector_id: number
  sector__name: string
  open_event_count: number
}

export interface ExecutiveSummary {
  total_subscribers: number
  average_health_score: number | null
  average_customer_experience_score: number | null
  top_risk_sectors: TopRiskSector[]
  recommendation_approval_rate_30d: number | null
}

/**
 * Same reason again: `NOCAlertsView` is a plain `APIView`. Shape
 * confirmed by reading `apps/dashboard/services.py::noc_alerts()`.
 */
export interface UnresolvedRFEvent {
  id: number
  event_type: string
  severity: string
  device_id: number | null
  sector_id: number | null
  detected_at: string
}

export interface HighRiskDevice {
  device_id: number
  risk_score: number
  risk_level: string
  computed_at: string
}

export interface FailedAutomationJob {
  id: number
  recommendation_id: number
  executed_at: string | null
  result: Record<string, unknown>
}

export interface PendingRecommendation {
  id: number
  sector_id: number
  recommendation_type: string
  risk_level: string
  created_at: string
}

export interface NOCAlerts {
  unresolved_rf_events: UnresolvedRFEvent[]
  high_risk_devices: HighRiskDevice[]
  failed_automation_jobs: FailedAutomationJob[]
  pending_recommendations: PendingRecommendation[]
}

/** Shared across `DashboardPage` and `NocAlertsPage` — one severity/risk
 * color scheme for the whole dashboard suite. */
export const SEVERITY_COLOR: Record<string, 'success' | 'warning' | 'error' | 'default'> = {
  low: 'success',
  medium: 'warning',
  high: 'error',
  critical: 'error',
}
