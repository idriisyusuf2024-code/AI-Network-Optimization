import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { DashboardPage } from './DashboardPage'
import type { NetworkOverview } from './dashboardTypes'

const { fetchNetworkOverviewMock } = vi.hoisted(() => ({ fetchNetworkOverviewMock: vi.fn() }))

vi.mock('@/api/dashboard', () => ({ fetchNetworkOverview: fetchNetworkOverviewMock }))

const sampleOverview: NetworkOverview = {
  towers_by_status: { active: 2 },
  sectors_by_status: { active: 2 },
  devices_by_status: { online: 1, unknown: 1 },
  subscribers_by_status: {},
  average_health_score: 74.9,
  unresolved_rf_events_by_severity: { high: 24, medium: 3 },
  pending_recommendations_count: 0,
  pending_automation_jobs_count: 0,
  failed_automation_jobs_count: 2,
}

function renderDashboard() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={queryClient}>
      <DashboardPage />
    </QueryClientProvider>,
  )
}

describe('DashboardPage', () => {
  it('shows a loading spinner initially', () => {
    fetchNetworkOverviewMock.mockReturnValue(new Promise(() => {}))

    renderDashboard()

    expect(screen.getByRole('progressbar')).toBeInTheDocument()
  })

  it('renders the network overview data once loaded', async () => {
    fetchNetworkOverviewMock.mockResolvedValue(sampleOverview)

    renderDashboard()

    expect(await screen.findByText('Network Overview')).toBeInTheDocument()
    expect(screen.getByText('74.9')).toBeInTheDocument()
    expect(screen.getByText('high: 24')).toBeInTheDocument()
    expect(screen.getByText('medium: 3')).toBeInTheDocument()
  })

  it('shows an error state when the request fails', async () => {
    fetchNetworkOverviewMock.mockRejectedValue(new Error('network down'))

    renderDashboard()

    expect(await screen.findByText(/failed to load network overview/i)).toBeInTheDocument()
  })

  it('shows a placeholder when the average health score is null', async () => {
    fetchNetworkOverviewMock.mockResolvedValue({ ...sampleOverview, average_health_score: null })

    renderDashboard()

    expect(await screen.findByText('Insufficient recent data')).toBeInTheDocument()
  })
})
