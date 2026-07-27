import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { useAuthStore } from '@/auth/store'
import type { CurrentUser } from '@/auth/types'
import { RecommendationsPage } from './RecommendationsPage'
import type { OptimizationRecommendation, RFSimulation } from './optimizationTypes'

const { fetchRecommendationsMock, approveRecommendationMock, rejectRecommendationMock, generateRecommendationsMock } =
  vi.hoisted(() => ({
    fetchRecommendationsMock: vi.fn(),
    approveRecommendationMock: vi.fn(),
    rejectRecommendationMock: vi.fn(),
    generateRecommendationsMock: vi.fn(),
  }))

vi.mock('@/api/optimization', () => ({
  fetchRecommendations: fetchRecommendationsMock,
  approveRecommendation: approveRecommendationMock,
  rejectRecommendation: rejectRecommendationMock,
  generateRecommendations: generateRecommendationsMock,
}))

function makeUser(role: CurrentUser['role']): CurrentUser {
  return {
    id: 1,
    username: 'test',
    email: '',
    first_name: '',
    last_name: '',
    role,
    phone_number: '',
    is_active: true,
    is_mfa_required: false,
    date_joined: '',
    last_login: null,
  }
}

const sampleSimulation: RFSimulation = {
  id: 1,
  sector: 2,
  simulation_type: 'width_change',
  input_parameters: {},
  baseline_snapshot: {},
  simulated_results: {
    baseline_coverage_radius_km: 10.7,
    candidate_coverage_radius_km: 10.7,
    subscribers_gained_count: 0,
    subscribers_lost_count: 0,
    subscribers_gained: [],
    subscribers_lost: [],
    baselinechannel_overlap_ratio: 0,
    candidatechannel_overlap_ratio: 0,
    estimated_interference_reduction_percent: 0,
    estimated_throughput_improvement_percent: -50,
    baseline_throughput_mbps_estimate: 70,
    candidate_throughput_mbps_estimate: 35,
  },
  confidence_score: 0.9,
  computed_at: '2026-07-23T11:56:58Z',
}

const sampleRecommendation: OptimizationRecommendation = {
  id: 2,
  sector: 2,
  sector_name: 'Sector A (North)',
  related_sector: null,
  related_sector_name: '',
  simulation: sampleSimulation,
  recommendation_type: 'channel_width',
  current_values: { channel_width_mhz: 20 },
  recommended_values: { channel_width_mhz: 10 },
  expected_improvement: { throughput_improvement_percent: -50 },
  confidence_score: 0.9,
  risk_level: 'medium',
  risk_factors: { is_reactive: true },
  rollback_plan: { revert_to: { channel_width_mhz: 20 } },
  status: 'pending',
  reviewed_by: null,
  reviewed_at: null,
  created_at: '2026-07-23T11:56:58Z',
  updated_at: '2026-07-23T11:56:58Z',
}

function renderPage() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={queryClient}>
      <RecommendationsPage />
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  fetchRecommendationsMock.mockReset()
  approveRecommendationMock.mockReset()
  rejectRecommendationMock.mockReset()
  generateRecommendationsMock.mockReset()
  useAuthStore.getState().clear()
})

describe('RecommendationsPage', () => {
  it('shows a loading spinner initially', () => {
    fetchRecommendationsMock.mockReturnValue(new Promise(() => {}))

    renderPage()

    expect(screen.getByRole('progressbar')).toBeInTheDocument()
  })

  it('shows an error state when the request fails', async () => {
    fetchRecommendationsMock.mockRejectedValue(new Error('network down'))

    renderPage()

    expect(await screen.findByText(/failed to load recommendations/i)).toBeInTheDocument()
  })

  it('shows an empty state when there are no recommendations', async () => {
    fetchRecommendationsMock.mockResolvedValue({ count: 0, next: null, previous: null, results: [] })

    renderPage()

    expect(await screen.findByText(/no recommendations match these filters/i)).toBeInTheDocument()
  })

  it('does not show the Generate button for a read-only user', async () => {
    useAuthStore.getState().setUser(makeUser('read_only'))
    fetchRecommendationsMock.mockResolvedValue({ count: 1, next: null, previous: null, results: [sampleRecommendation] })

    renderPage()

    await screen.findByText('Sector A (North)')
    expect(screen.queryByRole('button', { name: /generate recommendations/i })).not.toBeInTheDocument()
  })

  it('shows the Generate button for a NOC user and triggers it', async () => {
    useAuthStore.getState().setUser(makeUser('noc_engineer'))
    fetchRecommendationsMock.mockResolvedValue({ count: 1, next: null, previous: null, results: [sampleRecommendation] })
    generateRecommendationsMock.mockResolvedValue({ task_id: 'abc-123' })
    const user = userEvent.setup()

    renderPage()

    const button = await screen.findByRole('button', { name: /generate recommendations/i })
    await user.click(button)

    await waitFor(() => expect(generateRecommendationsMock).toHaveBeenCalled())
    expect(await screen.findByText(/task abc-123/i)).toBeInTheDocument()
  })

  it('opens the detail dialog on row click and shows Approve/Reject only for RF Engineer+', async () => {
    useAuthStore.getState().setUser(makeUser('rf_engineer'))
    fetchRecommendationsMock.mockResolvedValue({ count: 1, next: null, previous: null, results: [sampleRecommendation] })
    const user = userEvent.setup()

    renderPage()

    await user.click(await screen.findByText('Sector A (North)'))

    expect(await screen.findByRole('button', { name: /approve/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /reject/i })).toBeInTheDocument()
  })

  it('does not show Approve/Reject for a read-only user viewing the detail dialog', async () => {
    useAuthStore.getState().setUser(makeUser('read_only'))
    fetchRecommendationsMock.mockResolvedValue({ count: 1, next: null, previous: null, results: [sampleRecommendation] })
    const user = userEvent.setup()

    renderPage()

    await user.click(await screen.findByText('Sector A (North)'))

    expect(await screen.findByText('Simulation Results')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /approve/i })).not.toBeInTheDocument()
  })
})
