import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { NocAlertsPage } from './NocAlertsPage'
import type { NOCAlerts } from './dashboardTypes'

const { fetchNocAlertsMock, useQuerySpy } = vi.hoisted(() => ({
  fetchNocAlertsMock: vi.fn(),
  useQuerySpy: vi.fn(),
}))

vi.mock('@/api/dashboard', () => ({ fetchNocAlerts: fetchNocAlertsMock }))

// Spies on the *options* useQuery is called with, rather than simulating a
// real 30s wait via fake timers — directly verifies polling is actually
// configured without fighting TanStack Query's own internal scheduling.
vi.mock('@tanstack/react-query', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@tanstack/react-query')>()
  return {
    ...actual,
    useQuery: (options: Parameters<typeof actual.useQuery>[0]) => {
      useQuerySpy(options)
      return actual.useQuery(options)
    },
  }
})

const emptyAlerts: NOCAlerts = {
  unresolved_rf_events: [],
  high_risk_devices: [],
  failed_automation_jobs: [],
  pending_recommendations: [],
}

const sampleAlerts: NOCAlerts = {
  unresolved_rf_events: [
    { id: 1, event_type: 'interference', severity: 'high', device_id: 2, sector_id: 2, detected_at: '2026-07-25T10:00:00Z' },
  ],
  high_risk_devices: [
    { device_id: 2, risk_score: 92.5, risk_level: 'critical', computed_at: '2026-07-25T10:00:00Z' },
  ],
  failed_automation_jobs: [{ id: 5, recommendation_id: 3, executed_at: '2026-07-25T09:00:00Z', result: {} }],
  pending_recommendations: [
    { id: 3, sector_id: 2, recommendation_type: 'tx_power', risk_level: 'medium', created_at: '2026-07-25T08:00:00Z' },
  ],
}

function renderPage() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={queryClient}>
      <NocAlertsPage />
    </QueryClientProvider>,
  )
}

describe('NocAlertsPage', () => {
  it('shows a loading spinner initially', () => {
    fetchNocAlertsMock.mockReturnValue(new Promise(() => {}))

    renderPage()

    expect(screen.getByRole('progressbar')).toBeInTheDocument()
  })

  it('shows an error state when the request fails', async () => {
    fetchNocAlertsMock.mockRejectedValue(new Error('network down'))

    renderPage()

    expect(await screen.findByText(/failed to load noc alerts/i)).toBeInTheDocument()
  })

  it('shows empty-state messages when there is nothing to report', async () => {
    fetchNocAlertsMock.mockResolvedValue(emptyAlerts)

    renderPage()

    expect(await screen.findByText('No unresolved RF events.')).toBeInTheDocument()
    expect(screen.getByText('No high-risk devices.')).toBeInTheDocument()
    expect(screen.getByText('No failed automation jobs.')).toBeInTheDocument()
    expect(screen.getByText('No pending recommendations.')).toBeInTheDocument()
  })

  it('renders each category with real data', async () => {
    fetchNocAlertsMock.mockResolvedValue(sampleAlerts)

    renderPage()

    expect(await screen.findByText('Unresolved RF Events (1)')).toBeInTheDocument()
    expect(screen.getByText('interference')).toBeInTheDocument()
    expect(screen.getByText('High-Risk Devices (1)')).toBeInTheDocument()
    expect(screen.getByText('92.5')).toBeInTheDocument()
    expect(screen.getByText('Failed Automation Jobs (1)')).toBeInTheDocument()
    expect(screen.getByText('Pending Recommendations (1)')).toBeInTheDocument()
    expect(screen.getByText('tx_power')).toBeInTheDocument()
  })

  it('configures a 30-second poll on the underlying query', async () => {
    fetchNocAlertsMock.mockResolvedValue(emptyAlerts)

    renderPage()

    await screen.findByText('No unresolved RF events.')

    expect(useQuerySpy).toHaveBeenCalledWith(expect.objectContaining({ refetchInterval: 30_000 }))
  })
})
