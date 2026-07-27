import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { NotificationsPage } from './NotificationsPage'
import type { Notification } from '@/notifications/types'

const { fetchNotificationsMock, markNotificationReadMock, markAllNotificationsReadMock } = vi.hoisted(() => ({
  fetchNotificationsMock: vi.fn(),
  markNotificationReadMock: vi.fn(),
  markAllNotificationsReadMock: vi.fn(),
}))

vi.mock('@/api/notifications', () => ({
  fetchNotifications: fetchNotificationsMock,
  markNotificationRead: markNotificationReadMock,
  markAllNotificationsRead: markAllNotificationsReadMock,
}))

const sampleNotification: Notification = {
  id: 1,
  notification_type: 'rf_event',
  severity: 'critical',
  title: 'Interference detected',
  message: 'Sector A is experiencing interference.',
  resource_type: 'rf_event',
  resource_id: '9',
  is_read: false,
  created_at: '2026-07-25T10:00:00Z',
}

beforeEach(() => {
  fetchNotificationsMock.mockReset()
  markNotificationReadMock.mockReset()
  markAllNotificationsReadMock.mockReset()
})

function renderPage() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={queryClient}>
      <NotificationsPage />
    </QueryClientProvider>,
  )
}

describe('NotificationsPage', () => {
  it('shows a loading spinner initially', () => {
    fetchNotificationsMock.mockReturnValue(new Promise(() => {}))

    renderPage()

    expect(screen.getByRole('progressbar')).toBeInTheDocument()
  })

  it('shows an error state when the request fails', async () => {
    fetchNotificationsMock.mockRejectedValue(new Error('network down'))

    renderPage()

    expect(await screen.findByText(/failed to load notifications/i)).toBeInTheDocument()
  })

  it('shows an empty state when there are no notifications', async () => {
    fetchNotificationsMock.mockResolvedValue({ count: 0, next: null, previous: null, results: [] })

    renderPage()

    expect(await screen.findByText(/no notifications match these filters/i)).toBeInTheDocument()
  })

  it('renders notification rows and marks one read', async () => {
    fetchNotificationsMock.mockResolvedValue({ count: 1, next: null, previous: null, results: [sampleNotification] })
    markNotificationReadMock.mockResolvedValue({ ...sampleNotification, is_read: true })
    const user = userEvent.setup()

    renderPage()

    expect(await screen.findByText('Interference detected')).toBeInTheDocument()
    expect(screen.getByText('critical')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /mark read/i }))

    expect(markNotificationReadMock.mock.calls[0]?.[0]).toBe(1)
  })

  it('calls mark-all-read when the button is clicked', async () => {
    fetchNotificationsMock.mockResolvedValue({ count: 1, next: null, previous: null, results: [sampleNotification] })
    markAllNotificationsReadMock.mockResolvedValue({ marked_read: 1 })
    const user = userEvent.setup()

    renderPage()

    await screen.findByText('Interference detected')
    await user.click(screen.getByRole('button', { name: /mark all read/i }))

    expect(markAllNotificationsReadMock).toHaveBeenCalled()
  })

  it('refetches with the selected status filter', async () => {
    fetchNotificationsMock.mockResolvedValue({ count: 0, next: null, previous: null, results: [] })
    const user = userEvent.setup()

    renderPage()

    await screen.findByText(/no notifications match these filters/i)
    await user.click(screen.getByLabelText('Status'))
    await user.click(await screen.findByRole('option', { name: 'Unread' }))

    expect(fetchNotificationsMock).toHaveBeenCalledWith(expect.objectContaining({ is_read: false }))
  })
})
