import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { useAuthStore } from '@/auth/store'
import type { CurrentUser } from '@/auth/types'
import { AutomationJobsPage } from './AutomationJobsPage'
import type { AutomationJob } from './automationTypes'

const { fetchJobsMock, approveJobMock, executeJobMock, rollbackJobMock } = vi.hoisted(() => ({
  fetchJobsMock: vi.fn(),
  approveJobMock: vi.fn(),
  executeJobMock: vi.fn(),
  rollbackJobMock: vi.fn(),
}))

vi.mock('@/api/automation', () => ({
  fetchJobs: fetchJobsMock,
  approveJob: approveJobMock,
  executeJob: executeJobMock,
  rollbackJob: rollbackJobMock,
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

function makeJob(overrides: Partial<AutomationJob>): AutomationJob {
  return {
    id: 4,
    recommendation: 2,
    recommendation_type: 'channel_width',
    sector_name: 'Sector A (North)',
    execution_mode: 'manual',
    status: 'pending_approval',
    dry_run: true,
    scheduled_for: null,
    approved_by: null,
    approved_by_username: '',
    approved_at: null,
    executed_at: null,
    result: {},
    rollback_of: null,
    created_at: '2026-07-23T11:57:51Z',
    updated_at: '2026-07-23T11:57:51Z',
    ...overrides,
  }
}

function renderPage() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={queryClient}>
      <AutomationJobsPage />
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  fetchJobsMock.mockReset()
  approveJobMock.mockReset()
  executeJobMock.mockReset()
  rollbackJobMock.mockReset()
  useAuthStore.getState().clear()
})

describe('AutomationJobsPage', () => {
  it('shows a loading spinner initially', () => {
    fetchJobsMock.mockReturnValue(new Promise(() => {}))

    renderPage()

    expect(screen.getByRole('progressbar')).toBeInTheDocument()
  })

  it('shows an empty state when there are no jobs', async () => {
    fetchJobsMock.mockResolvedValue({ count: 0, next: null, previous: null, results: [] })

    renderPage()

    expect(await screen.findByText(/no automation jobs match these filters/i)).toBeInTheDocument()
  })

  it('shows no action buttons for a read-only user', async () => {
    useAuthStore.getState().setUser(makeUser('read_only'))
    fetchJobsMock.mockResolvedValue({ count: 1, next: null, previous: null, results: [makeJob({})] })

    renderPage()

    await screen.findByText('Sector A (North)')
    expect(screen.queryByRole('button', { name: /^approve$/i })).not.toBeInTheDocument()
  })

  it('shows Approve for a pending_approval job and calls the mutation', async () => {
    useAuthStore.getState().setUser(makeUser('rf_engineer'))
    fetchJobsMock.mockResolvedValue({ count: 1, next: null, previous: null, results: [makeJob({ status: 'pending_approval' })] })
    approveJobMock.mockResolvedValue(makeJob({ status: 'approved' }))
    const user = userEvent.setup()

    renderPage()

    const approveButton = await screen.findByRole('button', { name: /^approve$/i })
    await user.click(approveButton)

    // TanStack Query calls `mutationFn` with a second (client/meta) context
    // argument internally — assert on the first arg only.
    expect(approveJobMock.mock.calls[0]?.[0]).toBe(4)
  })

  it('shows Execute for an approved job and Rollback for a succeeded job', async () => {
    useAuthStore.getState().setUser(makeUser('rf_engineer'))
    fetchJobsMock.mockResolvedValue({
      count: 2,
      next: null,
      previous: null,
      results: [makeJob({ id: 5, status: 'approved' }), makeJob({ id: 6, status: 'succeeded' })],
    })

    renderPage()

    expect(await screen.findByRole('button', { name: /^execute$/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /^rollback$/i })).toBeInTheDocument()
  })

  it('does not show Rollback for a job that is itself a rollback', async () => {
    useAuthStore.getState().setUser(makeUser('rf_engineer'))
    fetchJobsMock.mockResolvedValue({
      count: 1,
      next: null,
      previous: null,
      results: [makeJob({ status: 'succeeded', rollback_of: 3 })],
    })

    renderPage()

    await screen.findByText('Sector A (North)')
    expect(screen.queryByRole('button', { name: /^rollback$/i })).not.toBeInTheDocument()
  })
})
