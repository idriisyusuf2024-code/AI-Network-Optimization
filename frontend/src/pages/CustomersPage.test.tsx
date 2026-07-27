import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { CustomersPage } from './CustomersPage'
import type { Subscriber } from '@/api/customers'
import { useAuthStore } from '@/auth/store'
import type { CurrentUser } from '@/auth/types'

const { fetchSubscribersMock, deleteSubscriberMock, fetchSectorsMock, fetchDevicesMock } = vi.hoisted(() => ({
  fetchSubscribersMock: vi.fn(),
  deleteSubscriberMock: vi.fn(),
  fetchSectorsMock: vi.fn(),
  fetchDevicesMock: vi.fn(),
}))

vi.mock('@/api/customers', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@/api/customers')>()),
  fetchSubscribers: fetchSubscribersMock,
  deleteSubscriber: deleteSubscriberMock,
}))
vi.mock('@/api/towers', () => ({ fetchSectors: fetchSectorsMock }))
vi.mock('@/api/devices', () => ({ fetchDevices: fetchDevicesMock }))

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

function makeSubscriber(overrides: Partial<Subscriber>): Subscriber {
  return {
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
    ...overrides,
  }
}

function renderPage() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={queryClient}>
      <CustomersPage />
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  fetchSubscribersMock.mockReset()
  deleteSubscriberMock.mockReset()
  fetchSectorsMock.mockReset()
  fetchDevicesMock.mockReset()
  fetchSectorsMock.mockResolvedValue({ count: 0, next: null, previous: null, results: [] })
  fetchDevicesMock.mockResolvedValue({ count: 0, next: null, previous: null, results: [] })
  useAuthStore.getState().clear()
})

describe('CustomersPage', () => {
  it('shows a loading spinner initially', () => {
    fetchSubscribersMock.mockReturnValue(new Promise(() => {}))

    renderPage()

    expect(screen.getByRole('progressbar')).toBeInTheDocument()
  })

  it('shows an error state when the request fails', async () => {
    fetchSubscribersMock.mockRejectedValue(new Error('network down'))

    renderPage()

    expect(await screen.findByText(/failed to load subscribers/i)).toBeInTheDocument()
  })

  it('shows an empty state when there are no subscribers', async () => {
    fetchSubscribersMock.mockResolvedValue({ count: 0, next: null, previous: null, results: [] })

    renderPage()

    expect(await screen.findByText(/no subscribers match these filters/i)).toBeInTheDocument()
  })

  it('renders subscriber rows', async () => {
    fetchSubscribersMock.mockResolvedValue({ count: 1, next: null, previous: null, results: [makeSubscriber({})] })

    renderPage()

    expect(await screen.findByText('Jane Doe')).toBeInTheDocument()
    expect(screen.getByText('ACC-3')).toBeInTheDocument()
  })

  it('hides Add/Edit/Delete for a read-only user', async () => {
    useAuthStore.getState().setUser(makeUser('read_only'))
    fetchSubscribersMock.mockResolvedValue({ count: 1, next: null, previous: null, results: [makeSubscriber({})] })

    renderPage()

    await screen.findByText('Jane Doe')
    expect(screen.queryByRole('button', { name: /add subscriber/i })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /^edit$/i })).not.toBeInTheDocument()
  })

  it('shows Add/Edit/Delete for an rf_engineer user and opens the create dialog', async () => {
    useAuthStore.getState().setUser(makeUser('rf_engineer'))
    fetchSubscribersMock.mockResolvedValue({ count: 1, next: null, previous: null, results: [makeSubscriber({})] })
    const user = userEvent.setup()

    renderPage()

    const addButton = await screen.findByRole('button', { name: /add subscriber/i })
    await user.click(addButton)

    expect(screen.getByRole('heading', { name: /add subscriber/i })).toBeInTheDocument()
  })

  it('deletes a subscriber after confirming', async () => {
    useAuthStore.getState().setUser(makeUser('rf_engineer'))
    fetchSubscribersMock.mockResolvedValue({ count: 1, next: null, previous: null, results: [makeSubscriber({})] })
    deleteSubscriberMock.mockResolvedValue(undefined)
    const user = userEvent.setup()

    renderPage()

    await user.click(await screen.findByRole('button', { name: /^delete$/i }))
    expect(screen.getByText(/delete "jane doe"/i)).toBeInTheDocument()

    const dialog = screen.getByRole('dialog')
    await user.click(within(dialog).getByRole('button', { name: /^delete$/i }))

    await vi.waitFor(() => expect(deleteSubscriberMock).toHaveBeenCalledWith(3))
  })
})
