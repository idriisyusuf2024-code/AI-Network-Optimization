import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { DeviceFormDialog } from './DeviceFormDialog'
import type { Device } from '@/api/devices'

const { createDeviceMock, updateDeviceMock, fetchSectorsMock } = vi.hoisted(() => ({
  createDeviceMock: vi.fn(),
  updateDeviceMock: vi.fn(),
  fetchSectorsMock: vi.fn(),
}))

vi.mock('@/api/devices', async (importOriginal) => ({
  ...(await importOriginal<typeof import('@/api/devices')>()),
  createDevice: createDeviceMock,
  updateDevice: updateDeviceMock,
}))
vi.mock('@/api/towers', () => ({ fetchSectors: fetchSectorsMock }))

const sampleDevice: Device = {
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
}

function renderDialog(device: Device | null, onClose = vi.fn()) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return {
    onClose,
    ...render(
      <QueryClientProvider client={queryClient}>
        <DeviceFormDialog open device={device} onClose={onClose} />
      </QueryClientProvider>,
    ),
  }
}

beforeEach(() => {
  createDeviceMock.mockReset()
  updateDeviceMock.mockReset()
  fetchSectorsMock.mockReset()
  fetchSectorsMock.mockResolvedValue({ count: 0, next: null, previous: null, results: [] })
})

describe('DeviceFormDialog', () => {
  it('disables Create until a name is entered', () => {
    renderDialog(null)

    expect(screen.getByRole('button', { name: /^create$/i })).toBeDisabled()
  })

  // Typing through a Select-heavy dialog measured close to the default
  // 5s timeout under full-suite load (passes cleanly in isolation) —
  // same note as the equivalent SubscriberFormDialog tests.
  it('creates a device with the entered name', async () => {
    createDeviceMock.mockResolvedValue({ id: 9 })
    const user = userEvent.setup()
    const { onClose } = renderDialog(null)

    await user.type(screen.getByLabelText(/^name/i), 'New Radio')
    await user.click(screen.getByRole('button', { name: /^create$/i }))

    expect(createDeviceMock.mock.calls[0]?.[0]).toEqual(
      expect.objectContaining({ name: 'New Radio', sector: null, mac_address: null, ip_address: null }),
    )
    await vi.waitFor(() => expect(onClose).toHaveBeenCalled())
  }, 10000)

  it('pre-fills fields in edit mode and shows a status selector', () => {
    renderDialog(sampleDevice)

    expect(screen.getByDisplayValue('Rocket-A')).toBeInTheDocument()
    expect(screen.getByDisplayValue('11:22:33:44:55:66')).toBeInTheDocument()
    expect(screen.getByLabelText(/status/i)).toBeInTheDocument()
  })

  it('updates a device on save', async () => {
    updateDeviceMock.mockResolvedValue({ id: 5 })
    const user = userEvent.setup()
    const { onClose } = renderDialog(sampleDevice)

    await user.click(screen.getByRole('button', { name: /^save$/i }))

    expect(updateDeviceMock.mock.calls[0]?.[0]).toBe(5)
    await vi.waitFor(() => expect(onClose).toHaveBeenCalled())
  })

  // Same Select-heavy-dialog timing note as above.
  it('shows an error message when the mutation fails', async () => {
    createDeviceMock.mockRejectedValue(new Error('Failed to create device'))
    const user = userEvent.setup()
    renderDialog(null)

    await user.type(screen.getByLabelText(/^name/i), 'New Radio')
    await user.click(screen.getByRole('button', { name: /^create$/i }))

    expect(await screen.findByText(/failed to create device/i)).toBeInTheDocument()
  }, 10000)
})
