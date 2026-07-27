import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { useAuthStore } from '@/auth/store'
import type { CurrentUser } from '@/auth/types'
import { ReportsPage } from './ReportsPage'
import type { Report } from './reportTypes'

const { fetchReportsMock, useQuerySpy } = vi.hoisted(() => ({
  fetchReportsMock: vi.fn(),
  useQuerySpy: vi.fn(),
}))

vi.mock('@/api/reports', () => ({
  fetchReports: fetchReportsMock,
  generateReport: vi.fn(),
  downloadReportCsv: vi.fn(),
}))

vi.mock('@tanstack/react-query', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@tanstack/react-query')>()
  return {
    ...actual,
    useQuery: (options: Parameters<typeof actual.useQuery>[0]) => {
      useQuerySpy(options)
      return actual.useQuery(options)
    },
  }
})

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

function makeReport(overrides: Partial<Report>): Report {
  return {
    id: 1,
    report_type: 'network_health',
    status: 'pending',
    period_start: '2026-07-01T00:00:00Z',
    period_end: '2026-07-25T00:00:00Z',
    requested_by: 2,
    requested_by_username: 'noc_test',
    data: {},
    narrative: '',
    error: '',
    generated_at: null,
    created_at: '2026-07-25T10:00:00Z',
    ...overrides,
  }
}

function renderPage() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={queryClient}>
      <ReportsPage />
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  fetchReportsMock.mockReset()
  useQuerySpy.mockReset()
  useAuthStore.getState().clear()
})

describe('ReportsPage', () => {
  it('shows a loading spinner initially', () => {
    fetchReportsMock.mockReturnValue(new Promise(() => {}))

    renderPage()

    expect(screen.getByRole('progressbar')).toBeInTheDocument()
  })

  it('shows an error state when the request fails', async () => {
    fetchReportsMock.mockRejectedValue(new Error('network down'))

    renderPage()

    expect(await screen.findByText(/failed to load reports/i)).toBeInTheDocument()
  })

  it('shows an empty state when there are no reports', async () => {
    fetchReportsMock.mockResolvedValue({ count: 0, next: null, previous: null, results: [] })

    renderPage()

    expect(await screen.findByText(/no reports match these filters/i)).toBeInTheDocument()
  })

  it('renders report rows', async () => {
    fetchReportsMock.mockResolvedValue({
      count: 1,
      next: null,
      previous: null,
      results: [makeReport({ status: 'completed' })],
    })

    renderPage()

    expect(await screen.findByText('Network Health')).toBeInTheDocument()
    expect(screen.getByText('completed')).toBeInTheDocument()
    expect(screen.getByText('noc_test')).toBeInTheDocument()
  })

  it('hides the Generate Report button for a read-only user', async () => {
    useAuthStore.getState().setUser(makeUser('read_only'))
    fetchReportsMock.mockResolvedValue({ count: 0, next: null, previous: null, results: [] })

    renderPage()

    await screen.findByText(/no reports match these filters/i)
    expect(screen.queryByRole('button', { name: /generate report/i })).not.toBeInTheDocument()
  })

  it('shows the Generate Report button for a noc_engineer user and opens the dialog', async () => {
    useAuthStore.getState().setUser(makeUser('noc_engineer'))
    fetchReportsMock.mockResolvedValue({ count: 0, next: null, previous: null, results: [] })
    const user = userEvent.setup()

    renderPage()

    const generateButton = await screen.findByRole('button', { name: /generate report/i })
    await user.click(generateButton)

    expect(screen.getByRole('heading', { name: /generate report/i })).toBeInTheDocument()
  })

  it('opens the detail dialog when a row is clicked', async () => {
    fetchReportsMock.mockResolvedValue({
      count: 1,
      next: null,
      previous: null,
      results: [makeReport({ id: 7, status: 'pending' })],
    })
    const user = userEvent.setup()

    renderPage()

    await user.click(await screen.findByText('Network Health'))

    expect(screen.getByText('Network Health Report #7')).toBeInTheDocument()
    expect(screen.getByText(/still generating/i)).toBeInTheDocument()
  })

  it('polls every 5s only while a pending report is present', async () => {
    fetchReportsMock.mockResolvedValue({ count: 0, next: null, previous: null, results: [] })

    renderPage()

    await screen.findByText(/no reports match these filters/i)

    const options = useQuerySpy.mock.calls[0]?.[0] as { refetchInterval: (q: unknown) => number | false }
    expect(options.refetchInterval({ state: { data: { results: [makeReport({ status: 'pending' })] } } })).toBe(5000)
    expect(options.refetchInterval({ state: { data: { results: [makeReport({ status: 'completed' })] } } })).toBe(false)
    expect(options.refetchInterval({ state: { data: undefined } })).toBe(false)
  })
})
