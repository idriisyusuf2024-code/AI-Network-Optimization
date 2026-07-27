import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ReportDetailDialog } from './ReportDetailDialog'
import type { Report } from '@/pages/reportTypes'

const { downloadReportCsvMock } = vi.hoisted(() => ({ downloadReportCsvMock: vi.fn() }))

vi.mock('@/api/reports', () => ({ downloadReportCsv: downloadReportCsvMock }))

function makeReport(overrides: Partial<Report>): Report {
  return {
    id: 1,
    report_type: 'network_health',
    status: 'completed',
    period_start: '2026-07-01T00:00:00Z',
    period_end: '2026-07-25T00:00:00Z',
    requested_by: 2,
    requested_by_username: 'noc_test',
    data: {},
    narrative: '',
    error: '',
    generated_at: '2026-07-25T10:05:00Z',
    created_at: '2026-07-25T10:00:00Z',
    ...overrides,
  }
}

function renderDialog(report: Report | null, onClose = vi.fn()) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return {
    onClose,
    ...render(
      <QueryClientProvider client={queryClient}>
        <ReportDetailDialog report={report} onClose={onClose} />
      </QueryClientProvider>,
    ),
  }
}

beforeEach(() => {
  downloadReportCsvMock.mockReset()
})

describe('ReportDetailDialog', () => {
  it('shows a generating message for a pending report', () => {
    renderDialog(makeReport({ status: 'pending' }))

    expect(screen.getByText(/still generating/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /download csv/i })).toBeDisabled()
  })

  it('shows the error message for a failed report', () => {
    renderDialog(makeReport({ status: 'failed', error: 'Celery task exploded.' }))

    expect(screen.getByText('Celery task exploded.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /download csv/i })).toBeDisabled()
  })

  it('renders the narrative paragraph when present', () => {
    renderDialog(
      makeReport({
        status: 'completed',
        narrative: 'Network health held steady this period with no major incidents.',
        data: {
          rows: [],
          summary: { device_count: 0, average_score_overall: null, rf_events_by_type: {}, rf_events_by_severity: {} },
        },
      }),
    )

    expect(screen.getByText('Network health held steady this period with no major incidents.')).toBeInTheDocument()
  })

  it('renders nothing extra when the narrative is empty', () => {
    renderDialog(
      makeReport({
        status: 'completed',
        narrative: '',
        data: {
          rows: [],
          summary: { device_count: 0, average_score_overall: null, rf_events_by_type: {}, rf_events_by_severity: {} },
        },
      }),
    )

    expect(screen.queryByText(/network health held steady/i)).not.toBeInTheDocument()
  })

  it('renders network_health summary and rows', () => {
    renderDialog(
      makeReport({
        status: 'completed',
        data: {
          rows: [{ device_id: 1, device__name: 'Rocket-A', average_score: 82.5, sample_count: 10 }],
          summary: {
            device_count: 1,
            average_score_overall: 82.5,
            rf_events_by_type: { interference: 2 },
            rf_events_by_severity: { high: 1 },
          },
        },
      }),
    )

    expect(screen.getByText('Rocket-A')).toBeInTheDocument()
    expect(screen.getByText('interference: 2')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /download csv/i })).toBeEnabled()
  })

  it('renders capacity_planning summary and rows', () => {
    renderDialog(
      makeReport({
        report_type: 'capacity_planning',
        status: 'completed',
        data: {
          rows: [
            {
              sector_id: 2,
              sector_name: 'Sector A (North)',
              prediction_type: 'congestion',
              predicted_value: 0.8,
              confidence_score: 0.7,
              horizon: '7d',
              computed_at: '2026-07-20T00:00:00Z',
            },
          ],
          summary: { sector_count: 1, average_confidence: 0.7 },
        },
      }),
    )

    expect(screen.getByText('Sector A (North)')).toBeInTheDocument()
    expect(screen.getByText('congestion')).toBeInTheDocument()
  })

  it('renders optimization_activity summary and rows', () => {
    renderDialog(
      makeReport({
        report_type: 'optimization_activity',
        status: 'completed',
        data: {
          rows: [
            {
              id: 3,
              sector_id: 2,
              recommendation_type: 'tx_power',
              status: 'applied',
              risk_level: 'medium',
              confidence_score: 0.9,
              created_at: '2026-07-20T00:00:00Z',
            },
          ],
          summary: {
            recommendations_by_status: { applied: 1 },
            recommendations_by_type: { tx_power: 1 },
            automation_jobs_by_status: { succeeded: 1 },
            approval_rate: 1,
          },
        },
      }),
    )

    expect(screen.getByText('tx power')).toBeInTheDocument()
    expect(screen.getByText('100.0%')).toBeInTheDocument()
  })

  it('renders customer_experience summary and rows', () => {
    renderDialog(
      makeReport({
        report_type: 'customer_experience',
        status: 'completed',
        data: {
          rows: [
            {
              subscriber_id: 5,
              subscriber_account_number: 'ACC-5',
              score: 91.2,
              label: 'excellent',
              computed_at: '2026-07-20T00:00:00Z',
            },
          ],
          summary: { subscriber_count: 1, average_score: 91.2, poor_experience_count: 0 },
        },
      }),
    )

    expect(screen.getByText('ACC-5')).toBeInTheDocument()
    expect(screen.getByText('excellent')).toBeInTheDocument()
  })

  it('triggers a CSV download when the button is clicked', async () => {
    const blob = new Blob(['a,b\n1,2'], { type: 'text/csv' })
    downloadReportCsvMock.mockResolvedValue(blob)
    const createObjectURL = vi.fn(() => 'blob:mock-url')
    const revokeObjectURL = vi.fn()
    vi.stubGlobal('URL', { ...URL, createObjectURL, revokeObjectURL })
    const clickSpy = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
    const user = userEvent.setup()

    renderDialog(
      makeReport({
        status: 'completed',
        data: { rows: [], summary: { device_count: 0, average_score_overall: null, rf_events_by_type: {}, rf_events_by_severity: {} } },
      }),
    )

    await user.click(screen.getByRole('button', { name: /download csv/i }))

    await vi.waitFor(() => expect(downloadReportCsvMock.mock.calls[0]?.[0]).toBe(1))
    expect(createObjectURL).toHaveBeenCalledWith(blob)
    expect(clickSpy).toHaveBeenCalled()
    expect(revokeObjectURL).toHaveBeenCalledWith('blob:mock-url')

    clickSpy.mockRestore()
    vi.unstubAllGlobals()
  })

  it('shows a download error message on failure', async () => {
    downloadReportCsvMock.mockRejectedValue(new Error("Report is 'pending', not completed yet."))
    const user = userEvent.setup()

    renderDialog(
      makeReport({
        status: 'completed',
        data: { rows: [], summary: { device_count: 0, average_score_overall: null, rf_events_by_type: {}, rf_events_by_severity: {} } },
      }),
    )

    await user.click(screen.getByRole('button', { name: /download csv/i }))

    expect(await screen.findByText(/not completed yet/i)).toBeInTheDocument()
  })
})
