import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { SimulationPage } from './SimulationPage'
import type { RFSimulation } from './optimizationTypes'

const { simulateMock, fetchSectorsMock } = vi.hoisted(() => ({
  simulateMock: vi.fn(),
  fetchSectorsMock: vi.fn(),
}))

vi.mock('@/api/optimization', () => ({ simulate: simulateMock }))
vi.mock('@/api/towers', () => ({ fetchSectors: fetchSectorsMock }))

const sampleSectors = {
  count: 1,
  next: null,
  previous: null,
  results: [{ id: 2, name: 'Sector A (North)', tower_site_name: 'Sunset Ridge Tower' }],
}

const sampleSimulation: RFSimulation = {
  id: 1,
  sector: 2,
  simulation_type: 'coverage',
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
    estimated_throughput_improvement_percent: 0,
    baseline_throughput_mbps_estimate: 70,
    candidate_throughput_mbps_estimate: 70,
  },
  confidence_score: 0.9,
  computed_at: '2026-07-23T11:56:58Z',
}

function renderPage() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={queryClient}>
      <SimulationPage />
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  simulateMock.mockReset()
  fetchSectorsMock.mockReset()
  fetchSectorsMock.mockResolvedValue(sampleSectors)
})

describe('SimulationPage', () => {
  it('disables the Run Simulation button until a sector is selected', async () => {
    renderPage()

    await screen.findByLabelText(/sector/i)
    expect(screen.getByRole('button', { name: /run simulation/i })).toBeDisabled()
  })

  it('runs a simulation and renders the results', async () => {
    simulateMock.mockResolvedValue(sampleSimulation)
    const user = userEvent.setup()

    renderPage()

    await user.click(await screen.findByLabelText(/sector/i))
    await user.click(await screen.findByText('Sunset Ridge Tower / Sector A (North)'))
    await user.click(screen.getByRole('button', { name: /run simulation/i }))

    expect(await screen.findByText('Simulation Results')).toBeInTheDocument()
    expect(simulateMock).toHaveBeenCalledWith({ sector: 2, simulation_type: 'coverage' })
  })

  it('shows an error when the simulation fails', async () => {
    simulateMock.mockRejectedValue(new Error('Sector 2 is missing tx_power_dbm'))
    const user = userEvent.setup()

    renderPage()

    await user.click(await screen.findByLabelText(/sector/i))
    await user.click(await screen.findByText('Sunset Ridge Tower / Sector A (North)'))
    await user.click(screen.getByRole('button', { name: /run simulation/i }))

    expect(await screen.findByText(/missing tx_power_dbm/i)).toBeInTheDocument()
  })
})
