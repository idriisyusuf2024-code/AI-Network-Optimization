import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { SubscriberFormDialog } from './SubscriberFormDialog'
import type { Subscriber } from '@/api/customers'

const { createSubscriberMock, updateSubscriberMock, fetchSectorsMock, fetchDevicesMock } = vi.hoisted(() => ({
  createSubscriberMock: vi.fn(),
  updateSubscriberMock: vi.fn(),
  fetchSectorsMock: vi.fn(),
  fetchDevicesMock: vi.fn(),
}))

vi.mock('@/api/customers', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@/api/customers')>()),
  createSubscriber: createSubscriberMock,
  updateSubscriber: updateSubscriberMock,
}))
vi.mock('@/api/towers', () => ({ fetchSectors: fetchSectorsMock }))
vi.mock('@/api/devices', () => ({ fetchDevices: fetchDevicesMock }))

const sampleSubscriber: Subscriber = {
  id: 3,
  account_number: 'ACC-3',
  full_name: 'Jane Doe',
  email: 'jane@example.com',
  phone_number: '555-1234',
  service_address: '123 Main St',
  location: null,
  sector: 2,
  sector_name: 'Sector A (North)',
  device: 5,
  device_name: 'Rocket-A',
  plan_name: 'Residential 50/10',
  status: 'active',
  installed_at: '2026-01-15',
  created_at: '2026-01-15T00:00:00Z',
  updated_at: '2026-01-15T00:00:00Z',
}

function renderDialog(subscriber: Subscriber | null, onClose = vi.fn()) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return {
    onClose,
    ...render(
      <QueryClientProvider client={queryClient}>
        <SubscriberFormDialog open subscriber={subscriber} onClose={onClose} />
      </QueryClientProvider>,
    ),
  }
}

beforeEach(() => {
  createSubscriberMock.mockReset()
  updateSubscriberMock.mockReset()
  fetchSectorsMock.mockReset()
  fetchDevicesMock.mockReset()
  fetchSectorsMock.mockResolvedValue({ count: 0, next: null, previous: null, results: [] })
  fetchDevicesMock.mockResolvedValue({ count: 0, next: null, previous: null, results: [] })
})

describe('SubscriberFormDialog', () => {
  it('disables Create until account number and name are entered', () => {
    renderDialog(null)

    expect(screen.getByRole('button', { name: /^create$/i })).toBeDisabled()
  })

  // Two sequential user.type() calls into a Select-heavy dialog — measured
  // consistently close to the default 5s timeout under full-suite load
  // (passes cleanly in isolation), so given an explicit longer budget
  // instead of leaving it fragile.
  it('creates a subscriber with the entered fields', async () => {
    createSubscriberMock.mockResolvedValue({ id: 9 })
    const user = userEvent.setup()
    const { onClose } = renderDialog(null)

    await user.type(screen.getByLabelText(/account number/i), 'ACC-9')
    await user.type(screen.getByLabelText(/full name/i), 'New Customer')
    await user.click(screen.getByRole('button', { name: /^create$/i }))

    expect(createSubscriberMock.mock.calls[0]?.[0]).toEqual(
      expect.objectContaining({ account_number: 'ACC-9', full_name: 'New Customer', sector: null, device: null }),
    )
    await vi.waitFor(() => expect(onClose).toHaveBeenCalled())
  }, 10000)

  it('pre-fills fields in edit mode', () => {
    renderDialog(sampleSubscriber)

    expect(screen.getByDisplayValue('ACC-3')).toBeInTheDocument()
    expect(screen.getByDisplayValue('Jane Doe')).toBeInTheDocument()
    expect(screen.getByDisplayValue('Residential 50/10')).toBeInTheDocument()
  })

  it('updates a subscriber on save', async () => {
    updateSubscriberMock.mockResolvedValue({ id: 3 })
    const user = userEvent.setup()
    const { onClose } = renderDialog(sampleSubscriber)

    await user.click(screen.getByRole('button', { name: /^save$/i }))

    expect(updateSubscriberMock.mock.calls[0]?.[0]).toBe(3)
    await vi.waitFor(() => expect(onClose).toHaveBeenCalled())
  })

  // Same two-field-typing timing note as above.
  it('shows an error message when the mutation fails', async () => {
    createSubscriberMock.mockRejectedValue(new Error('Failed to create subscriber'))
    const user = userEvent.setup()
    renderDialog(null)

    await user.type(screen.getByLabelText(/account number/i), 'ACC-9')
    await user.type(screen.getByLabelText(/full name/i), 'New Customer')
    await user.click(screen.getByRole('button', { name: /^create$/i }))

    expect(await screen.findByText(/failed to create subscriber/i)).toBeInTheDocument()
  }, 10000)
})
