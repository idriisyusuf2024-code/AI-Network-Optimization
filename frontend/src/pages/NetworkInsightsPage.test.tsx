import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { NetworkInsightsPage } from './NetworkInsightsPage'

const { analyzeNetworkMock } = vi.hoisted(() => ({ analyzeNetworkMock: vi.fn() }))

vi.mock('@/api/insights', () => ({ analyzeNetwork: analyzeNetworkMock }))

function renderPage() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={queryClient}>
      <NetworkInsightsPage />
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  analyzeNetworkMock.mockReset()
})

describe('NetworkInsightsPage', () => {
  it('shows the Analyze Network button by default with no result', () => {
    renderPage()

    expect(screen.getByRole('button', { name: /analyze network/i })).toBeInTheDocument()
    expect(screen.queryByText(/no red flags/i)).not.toBeInTheDocument()
  })

  it('shows a pending label while the analysis is running', async () => {
    analyzeNetworkMock.mockReturnValue(new Promise(() => {}))
    const user = userEvent.setup()
    renderPage()

    await user.click(screen.getByRole('button', { name: /analyze network/i }))

    expect(screen.getByRole('button', { name: /analyzing/i })).toBeDisabled()
  })

  it('shows an error alert when the request fails', async () => {
    analyzeNetworkMock.mockRejectedValue(new Error('Failed to run network analysis'))
    const user = userEvent.setup()
    renderPage()

    await user.click(screen.getByRole('button', { name: /analyze network/i }))

    expect(await screen.findByText(/failed to run network analysis/i)).toBeInTheDocument()
  })

  it('shows the unavailable message when Gemini is unconfigured', async () => {
    analyzeNetworkMock.mockResolvedValue({ available: false, detail: 'AI analysis is unavailable right now.' })
    const user = userEvent.setup()
    renderPage()

    await user.click(screen.getByRole('button', { name: /analyze network/i }))

    expect(await screen.findByText(/ai analysis is unavailable right now/i)).toBeInTheDocument()
  })

  it('shows a healthy empty state when there are no faulty devices', async () => {
    analyzeNetworkMock.mockResolvedValue({
      available: true,
      summary: 'The network looks healthy right now.',
      faulty_devices: [],
    })
    const user = userEvent.setup()
    renderPage()

    await user.click(screen.getByRole('button', { name: /analyze network/i }))

    expect(await screen.findByText('The network looks healthy right now.')).toBeInTheDocument()
    expect(screen.getByText(/no red flags found/i)).toBeInTheDocument()
  })

  it('renders faulty devices with root cause and recommendation', async () => {
    analyzeNetworkMock.mockResolvedValue({
      available: true,
      summary: 'One device is showing signs of RF interference.',
      faulty_devices: [
        {
          device_id: 1,
          device_name: 'Rocket-A',
          issue: 'Low health score',
          root_cause: 'Weak RSSI',
          recommendation: 'Check alignment',
          severity: 'high',
        },
      ],
    })
    const user = userEvent.setup()
    renderPage()

    await user.click(screen.getByRole('button', { name: /analyze network/i }))

    expect(await screen.findByText('Rocket-A')).toBeInTheDocument()
    expect(screen.getByText('Weak RSSI')).toBeInTheDocument()
    expect(screen.getByText('Check alignment')).toBeInTheDocument()
    expect(screen.getByText('high')).toBeInTheDocument()
  })
})
