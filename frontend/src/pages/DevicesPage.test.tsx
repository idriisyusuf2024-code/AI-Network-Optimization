import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { DevicesPage } from './DevicesPage'
import type { Device } from '@/api/devices'
import { useAuthStore } from '@/auth/store'
import type { CurrentUser } from '@/auth/types'

const { fetchDevicesMock, deleteDeviceMock, fetchSectorsMock } = vi.hoisted(() => ({
  fetchDevicesMock: vi.fn(),
  deleteDeviceMock: vi.fn(),
  fetchSectorsMock: vi.fn(),
}))

vi.mock('@/api/devices', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@/api/devices')>()),
  fetchDevices: fetchDevicesMock,
  deleteDevice: deleteDeviceMock,
}))
vi.mock('@/api/towers', () => ({ fetchSectors: fetchSectorsMock }))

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

function makeDevice(overrides: Partial<Device>): Device {
  return {
    id: 5,
    sector: 2,
    sector_name: 'Sector A (North)',
    tower_site_name: 'Sheedaha',
    name: 'Rocket-A',
    hardware_model: 'rocket_m5',
    role: 'access_point',
    mac_address: '11:22:33:44:55:66',
    ip_address: '10.0.0.5',
    location: null,
    firmware_version: '',
    status: 'online',
    last_seen_at: null,
    external_aircontrol_id: '',
    created_at: '2026-07-01T00:00:00Z',
    updated_at: '2026-07-01T00:00:00Z',
    ...overrides,
  }
}

function renderPage() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={queryClient}>
      <DevicesPage />
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  fetchDevicesMock.mockReset()
  deleteDeviceMock.mockReset()
  fetchSectorsMock.mockReset()
  fetchSectorsMock.mockResolvedValue({ count: 0, next: null, previous: null, results: [] })
  useAuthStore.getState().clear()
})

describe('DevicesPage', () => {
  it('shows a loading spinner initially', () => {
    fetchDevicesMock.mockReturnValue(new Promise(() => {}))

    renderPage()

    expect(screen.getByRole('progressbar')).toBeInTheDocument()
  })

  it('shows an error state when the request fails', async () => {
    fetchDevicesMock.mockRejectedValue(new Error('network down'))

    renderPage()

    expect(await screen.findByText(/failed to load devices/i)).toBeInTheDocument()
  })

  it('shows an empty state when there are no devices', async () => {
    fetchDevicesMock.mockResolvedValue({ count: 0, next: null, previous: null, results: [] })

    renderPage()

    expect(await screen.findByText(/no devices match these filters/i)).toBeInTheDocument()
  })

  it('renders device rows', async () => {
    fetchDevicesMock.mockResolvedValue({ count: 1, next: null, previous: null, results: [makeDevice({})] })

    renderPage()

    expect(await screen.findByText('Rocket-A')).toBeInTheDocument()
    expect(screen.getByText('Sheedaha / Sector A (North)')).toBeInTheDocument()
  })

  it('hides Add/Edit/Delete for a read-only user', async () => {
    useAuthStore.getState().setUser(makeUser('read_only'))
    fetchDevicesMock.mockResolvedValue({ count: 1, next: null, previous: null, results: [makeDevice({})] })

    renderPage()

    await screen.findByText('Rocket-A')
    expect(screen.queryByRole('button', { name: /add device/i })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /^edit$/i })).not.toBeInTheDocument()
  })

  it('shows Add/Edit/Delete for an operations user and opens the create dialog', async () => {
    useAuthStore.getState().setUser(makeUser('operations'))
    fetchDevicesMock.mockResolvedValue({ count: 1, next: null, previous: null, results: [makeDevice({})] })
    const user = userEvent.setup()

    renderPage()

    const addButton = await screen.findByRole('button', { name: /add device/i })
    await user.click(addButton)

    expect(screen.getByRole('heading', { name: /add device/i })).toBeInTheDocument()
  })

  it('deletes a device after confirming', async () => {
    useAuthStore.getState().setUser(makeUser('operations'))
    fetchDevicesMock.mockResolvedValue({ count: 1, next: null, previous: null, results: [makeDevice({})] })
    deleteDeviceMock.mockResolvedValue(undefined)
    const user = userEvent.setup()

    renderPage()

    await user.click(await screen.findByRole('button', { name: /^delete$/i }))
    expect(screen.getByText(/delete "rocket-a"/i)).toBeInTheDocument()

    const dialog = screen.getByRole('dialog')
    const { getByRole } = within(dialog)
    await user.click(getByRole('button', { name: /^delete$/i }))

    await vi.waitFor(() => expect(deleteDeviceMock).toHaveBeenCalledWith(5))
  })
})
