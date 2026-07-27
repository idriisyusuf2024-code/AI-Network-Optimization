import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { MemoryRouter } from 'react-router'
import { useAuthStore } from '@/auth/store'
import { LoginPage } from './LoginPage'

const { loginMock } = vi.hoisted(() => ({ loginMock: vi.fn() }))

vi.mock('@/auth/api', async () => {
  const actual = await vi.importActual<typeof import('@/auth/api')>('@/auth/api')
  return { ...actual, login: loginMock }
})

function renderLoginPage() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <LoginPage />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  useAuthStore.getState().clear()
  loginMock.mockReset()
})

describe('LoginPage', () => {
  it('submits username and password', async () => {
    loginMock.mockResolvedValue({ access: 'a', refresh: 'r' })
    globalThis.fetch = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      headers: { get: (name: string) => (name.toLowerCase() === 'content-type' ? 'application/json' : null) },
      json: async () => ({
        id: 1,
        username: 'rfeng',
        email: '',
        first_name: '',
        last_name: '',
        role: 'rf_engineer',
        phone_number: '',
        is_active: true,
        is_mfa_required: false,
        date_joined: '',
        last_login: null,
      }),
    }) as unknown as typeof fetch

    const user = userEvent.setup()
    renderLoginPage()

    await user.type(screen.getByLabelText(/username/i), 'rfeng')
    await user.type(screen.getByLabelText(/^password/i), 'S3cret!')
    await user.click(screen.getByRole('button', { name: /sign in/i }))

    await waitFor(() => {
      expect(loginMock).toHaveBeenCalledWith({ username: 'rfeng', password: 'S3cret!' })
    })
  })

  it('shows an MFA field when the backend signals it is required', async () => {
    const { LoginError } = await import('@/auth/api')
    loginMock.mockRejectedValueOnce(new LoginError({ otp_token: ['MFA code is required for this account.'] }))

    const user = userEvent.setup()
    renderLoginPage()

    await user.type(screen.getByLabelText(/username/i), 'rfeng')
    await user.type(screen.getByLabelText(/^password/i), 'S3cret!')
    await user.click(screen.getByRole('button', { name: /sign in/i }))

    expect(await screen.findByLabelText(/mfa code/i)).toBeInTheDocument()
  })

  it('shows an error message on invalid credentials', async () => {
    const { LoginError } = await import('@/auth/api')
    loginMock.mockRejectedValueOnce(new LoginError({ non_field_errors: ['Invalid username or password.'] }))

    const user = userEvent.setup()
    renderLoginPage()

    await user.type(screen.getByLabelText(/username/i), 'rfeng')
    await user.type(screen.getByLabelText(/^password/i), 'wrong')
    await user.click(screen.getByRole('button', { name: /sign in/i }))

    expect(await screen.findByText('Invalid username or password.')).toBeInTheDocument()
  })
})
