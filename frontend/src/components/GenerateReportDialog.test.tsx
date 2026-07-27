import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { GenerateReportDialog } from './GenerateReportDialog'

const { generateReportMock } = vi.hoisted(() => ({ generateReportMock: vi.fn() }))

vi.mock('@/api/reports', () => ({ generateReport: generateReportMock }))

function renderDialog(onClose = vi.fn()) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return {
    onClose,
    ...render(
      <QueryClientProvider client={queryClient}>
        <GenerateReportDialog open onClose={onClose} />
      </QueryClientProvider>,
    ),
  }
}

beforeEach(() => {
  generateReportMock.mockReset()
})

describe('GenerateReportDialog', () => {
  it('disables Generate until both period fields are filled', () => {
    renderDialog()

    expect(screen.getByRole('button', { name: /^generate$/i })).toBeDisabled()
  })

  it('generates a report with the ISO-converted period and closes on success', async () => {
    generateReportMock.mockResolvedValue({ id: 1, status: 'pending' })
    const user = userEvent.setup()
    const { onClose } = renderDialog()

    await user.type(screen.getByLabelText(/period start/i), '2026-07-01T00:00')
    await user.type(screen.getByLabelText(/period end/i), '2026-07-25T00:00')
    await user.click(screen.getByRole('button', { name: /^generate$/i }))

    expect(generateReportMock.mock.calls[0]?.[0]).toEqual({
      report_type: 'network_health',
      period_start: new Date('2026-07-01T00:00').toISOString(),
      period_end: new Date('2026-07-25T00:00').toISOString(),
    })
    await vi.waitFor(() => expect(onClose).toHaveBeenCalled())
  })

  it('shows the backend validation error on failure', async () => {
    generateReportMock.mockRejectedValue(new Error('period_start must be before period_end.'))
    const user = userEvent.setup()
    renderDialog()

    await user.type(screen.getByLabelText(/period start/i), '2026-07-25T00:00')
    await user.type(screen.getByLabelText(/period end/i), '2026-07-01T00:00')
    await user.click(screen.getByRole('button', { name: /^generate$/i }))

    expect(await screen.findByText(/period_start must be before period_end/i)).toBeInTheDocument()
  })
})
