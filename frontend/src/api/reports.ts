import { apiClient } from './client'
import type { GenerateReportRequest, Report, ReportStatus, ReportType } from '@/pages/reportTypes'

export interface ReportFilters {
  report_type?: ReportType
  status?: ReportStatus
}

export async function fetchReports(filters: ReportFilters = {}) {
  const { data, error, response } = await apiClient.GET('/api/v1/reports/', {
    params: { query: filters },
  })
  if (error || !response.ok) {
    throw new Error('Failed to fetch reports')
  }
  return data
}

export async function fetchReport(id: number): Promise<Report> {
  const { data, error, response } = await apiClient.GET('/api/v1/reports/{id}/', {
    params: { path: { id } },
  })
  if (error || !response.ok) {
    throw new Error('Failed to fetch report')
  }
  return data
}

/**
 * `reports_generate_create`'s generated schema has no requestBody and a
 * bodyless 200 — `GenerateReportView` is a plain `APIView` with no
 * `serializer_class` DRF can introspect for the request. The real
 * endpoint requires a JSON body and returns the full `Report` at 202.
 * On the one validation rule the backend enforces
 * (`period_start must be before period_end`, confirmed in
 * `apps/reports/serializers.py::GenerateReportSerializer.validate`), DRF
 * raises a plain `ValidationError`, which serializes as
 * `{non_field_errors: [message]}` — surfaced here instead of a generic
 * failure string.
 */
export async function generateReport(request: GenerateReportRequest): Promise<Report> {
  const { data, error, response } = await apiClient.POST('/api/v1/reports/generate/', {
    body: request as never,
  })
  if (error || !response.ok) {
    const detail = (error as { non_field_errors?: string[] } | undefined)?.non_field_errors?.[0]
    throw new Error(detail ?? 'Failed to generate report')
  }
  return data as unknown as Report
}

/**
 * `reports_csv_retrieve`'s generated schema wrongly types this as a 200
 * JSON `Report` — the real response is `text/csv` binary content (or a
 * 400 JSON `{detail}` if the report isn't completed yet, confirmed in
 * `apps/reports/views.py::ReportViewSet.export_csv`). Fetched with
 * `parseAs: 'blob'` so it still goes through `apiClient`'s existing
 * auth-header/401-refresh middleware instead of a hand-rolled fetch.
 */
export async function downloadReportCsv(id: number): Promise<Blob> {
  const { data, error, response } = await apiClient.GET('/api/v1/reports/{id}/csv/', {
    params: { path: { id } },
    parseAs: 'blob',
  })
  if (error || !response.ok) {
    // On a non-2xx response openapi-fetch always reads the body as text
    // and tries to JSON.parse it (regardless of `parseAs`), so `error`
    // is already the parsed `{detail}` object here, not a Blob.
    const detail = (error as { detail?: string } | undefined)?.detail
    throw new Error(detail ?? 'Failed to download report CSV')
  }
  return data as unknown as Blob
}
