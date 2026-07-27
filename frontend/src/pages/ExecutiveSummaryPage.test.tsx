import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { ExecutiveSummaryPage } from './ExecutiveSummaryPage'
import type { ExecutiveSummary } from './dashboardTypes'

const { fetchExecutiveSummaryMock } = vi.hoisted(() => ({ fetchExecutiveSummaryMock: vi.fn() }))

vi.mock('@/api/dashboard', () => ({ fetchExecutiveSummary: fetchExecutiveSummaryMock }))

const sampleSummary: ExecutiveSummary = {
  total_subscribers: 42,
  average_health_score: 74.9,
  average_customer_experience_score: 81.234,
  top_risk_sectors: [
    { sector_id: 2, sector__name: 'Sector A (North)', open_event_count: 5 },
    { sector_id: 1, sector__name: 'Sheedaha', open_event_count: 1 },
  ],
  recommendation_approval_rate_30d: 0.667,
}

function renderPage() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={queryClient}>
      <ExecutiveSummaryPage />
    </QueryClientProvider>,
  )
}

describe('ExecutiveSummaryPage', () => {
  it('shows a loading spinner initially', () => {
    fetchExecutiveSummaryMock.mockReturnValue(new Promise(() => {}))

    renderPage()

    expect(screen.getByRole('progressbar')).toBeInTheDocument()
  })

  it('shows an error state when the request fails', async () => {
    fetchExecutiveSummaryMock.mockRejectedValue(new Error('network down'))

    renderPage()

    expect(await screen.findByText(/failed to load executive summary/i)).toBeInTheDocument()
  })

  it('renders KPI values and the top risk sectors table', async () => {
    fetchExecutiveSummaryMock.mockResolvedValue(sampleSummary)

    renderPage()

    expect(await screen.findByText('42')).toBeInTheDocument()
    expect(screen.getByText('74.9')).toBeInTheDocument()
    expect(screen.getByText('81.2')).toBeInTheDocument()
    expect(screen.getByText('66.7%')).toBeInTheDocument()
    expect(screen.getByText('Sector A (North)')).toBeInTheDocument()
    expect(screen.getByText('Sheedaha')).toBeInTheDocument()
  })

  it('shows insufficient-data hints when scores are null', async () => {
    fetchExecutiveSummaryMock.mockResolvedValue({
      ...sampleSummary,
      average_health_score: null,
      average_customer_experience_score: null,
      recommendation_approval_rate_30d: null,
    })

    renderPage()

    expect(await screen.findAllByText('—')).toHaveLength(3)
    expect(screen.getByText(/no decided recommendations/i)).toBeInTheDocument()
  })

  it('shows an empty state when there are no risk sectors', async () => {
    fetchExecutiveSummaryMock.mockResolvedValue({ ...sampleSummary, top_risk_sectors: [] })

    renderPage()

    expect(await screen.findByText(/no sectors currently have unresolved rf events/i)).toBeInTheDocument()
  })
})
