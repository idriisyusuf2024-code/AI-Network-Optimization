import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { act } from 'react'
import { MemoryRouter, Route, Routes } from 'react-router'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { NotificationBell } from './NotificationBell'
import type { Notification } from '@/notifications/types'

const {
  fetchNotificationsMock,
  markNotificationReadMock,
  markAllNotificationsReadMock,
  useNotificationsSocketMock,
} = vi.hoisted(() => ({
  fetchNotificationsMock: vi.fn(),
  markNotificationReadMock: vi.fn(),
  markAllNotificationsReadMock: vi.fn(),
  useNotificationsSocketMock: vi.fn(),
}))

vi.mock('@/api/notifications', () => ({
  fetchNotifications: fetchNotificationsMock,
  markNotificationRead: markNotificationReadMock,
  markAllNotificationsRead: markAllNotificationsReadMock,
}))

vi.mock('@/notifications/useNotificationsSocket', () => ({
  useNotificationsSocket: useNotificationsSocketMock,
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
  useNotificationsSocketMock.mockReset()
})

function renderBell() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={['/']}>
        <Routes>
          <Route path="/" element={<NotificationBell />} />
          <Route path="/notifications" element={<div>Notifications Page</div>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('NotificationBell', () => {
  it('shows the unread count as a badge', async () => {
    fetchNotificationsMock.mockResolvedValue({ count: 3, next: null, previous: null, results: [sampleNotification] })

    renderBell()

    expect(await screen.findByText('3')).toBeInTheDocument()
  })

  it('opens the popover and lists unread notifications', async () => {
    fetchNotificationsMock.mockResolvedValue({ count: 1, next: null, previous: null, results: [sampleNotification] })
    const user = userEvent.setup()

    renderBell()
    await screen.findByText('1')
    await user.click(screen.getByRole('button', { name: /notifications/i }))

    expect(screen.getByText('Interference detected')).toBeInTheDocument()
  })

  it('marks a notification read when clicked', async () => {
    fetchNotificationsMock.mockResolvedValue({ count: 1, next: null, previous: null, results: [sampleNotification] })
    markNotificationReadMock.mockResolvedValue({ ...sampleNotification, is_read: true })
    const user = userEvent.setup()

    renderBell()
    await screen.findByText('1')
    await user.click(screen.getByRole('button', { name: /notifications/i }))
    await user.click(screen.getByText('Interference detected'))

    expect(markNotificationReadMock.mock.calls[0]?.[0]).toBe(1)
  })

  it('marks all read when the button is clicked', async () => {
    fetchNotificationsMock.mockResolvedValue({ count: 1, next: null, previous: null, results: [sampleNotification] })
    markAllNotificationsReadMock.mockResolvedValue({ marked_read: 1 })
    const user = userEvent.setup()

    renderBell()
    await screen.findByText('1')
    await user.click(screen.getByRole('button', { name: /notifications/i }))
    await user.click(screen.getByRole('button', { name: /mark all read/i }))

    expect(markAllNotificationsReadMock).toHaveBeenCalled()
  })

  it('navigates to /notifications when "View all" is clicked', async () => {
    fetchNotificationsMock.mockResolvedValue({ count: 0, next: null, previous: null, results: [] })
    const user = userEvent.setup()

    renderBell()
    await user.click(screen.getByRole('button', { name: /notifications/i }))
    await user.click(screen.getByRole('button', { name: /view all/i }))

    expect(await screen.findByText('Notifications Page')).toBeInTheDocument()
  })

  it('shows a toast when the socket hook delivers a message', async () => {
    fetchNotificationsMock.mockResolvedValue({ count: 0, next: null, previous: null, results: [] })

    renderBell()

    const onMessage = useNotificationsSocketMock.mock.calls[0]?.[0] as (msg: { title: string }) => void
    act(() => {
      onMessage({ title: 'New RF event' })
    })

    expect(await screen.findByText('New RF event')).toBeInTheDocument()
  })
})
