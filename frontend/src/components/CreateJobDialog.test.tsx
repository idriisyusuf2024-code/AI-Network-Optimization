import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { CreateJobDialog } from './CreateJobDialog'

const { createJobMock } = vi.hoisted(() => ({ createJobMock: vi.fn() }))

vi.mock('@/api/automation', () => ({ createJob: createJobMock }))

function renderDialog(onClose = vi.fn()) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return {
    onClose,
    ...render(
      <QueryClientProvider client={queryClient}>
        <CreateJobDialog open recommendationId={2} onClose={onClose} />
      </QueryClientProvider>,
    ),
  }
}

beforeEach(() => {
  createJobMock.mockReset()
})

describe('CreateJobDialog', () => {
  it('defaults to manual execution mode with dry run checked', () => {
    renderDialog()

    expect(screen.getByRole('checkbox', { name: /dry run/i })).toBeChecked()
    expect(screen.queryByLabelText(/scheduled for/i)).not.toBeInTheDocument()
  })

  it('creates a job with the default settings and closes on success', async () => {
    createJobMock.mockResolvedValue({ id: 10 })
    const user = userEvent.setup()
    const { onClose } = renderDialog()

    await user.click(screen.getByRole('button', { name: /create job/i }))

    expect(createJobMock).toHaveBeenCalledWith({
      recommendation: 2,
      execution_mode: 'manual',
      dry_run: true,
      scheduled_for: null,
    })
    expect(await screen.findByRole('button', { name: /create job/i })).toBeInTheDocument()
    await vi.waitFor(() => expect(onClose).toHaveBeenCalled())
  })

  it('shows an error message when job creation fails', async () => {
    createJobMock.mockRejectedValue(new Error('Automatic execution is disabled.'))
    const user = userEvent.setup()
    renderDialog()

    await user.click(screen.getByRole('button', { name: /create job/i }))

    expect(await screen.findByText(/automatic execution is disabled/i)).toBeInTheDocument()
  })
})
