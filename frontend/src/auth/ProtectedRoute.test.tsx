import { render, screen } from '@testing-library/react'
import { beforeEach, describe, expect, it } from 'vitest'
import { MemoryRouter, Route, Routes } from 'react-router'
import { ProtectedRoute } from './ProtectedRoute'
import { useAuthStore } from './store'
import type { CurrentUser } from './types'

const rfEngineer: CurrentUser = {
  id: 1,
  username: 'rfeng',
  email: 'rfeng@example.com',
  first_name: '',
  last_name: '',
  role: 'rf_engineer',
  phone_number: '',
  is_active: true,
  is_mfa_required: false,
  date_joined: '2026-01-01T00:00:00Z',
  last_login: null,
}

function renderProtected(initialEntry: string, allowedRoles?: CurrentUser['role'][]) {
  return render(
    <MemoryRouter initialEntries={[initialEntry]}>
      <Routes>
        <Route path="/login" element={<div>Login Page</div>} />
        <Route path="/" element={<div>Home</div>} />
        <Route
          path="/restricted"
          element={
            <ProtectedRoute allowedRoles={allowedRoles}>
              <div>Protected Content</div>
            </ProtectedRoute>
          }
        />
      </Routes>
    </MemoryRouter>,
  )
}

beforeEach(() => {
  useAuthStore.getState().clear()
  useAuthStore.getState().setHydrating(false)
})

describe('ProtectedRoute', () => {
  it('shows a spinner while hydrating', () => {
    useAuthStore.getState().setHydrating(true)

    renderProtected('/restricted')

    expect(screen.queryByText('Protected Content')).not.toBeInTheDocument()
    expect(screen.getByRole('progressbar')).toBeInTheDocument()
  })

  it('redirects to /login when there is no session', () => {
    renderProtected('/restricted')

    expect(screen.getByText('Login Page')).toBeInTheDocument()
    expect(screen.queryByText('Protected Content')).not.toBeInTheDocument()
  })

  it('renders children when authenticated', () => {
    useAuthStore.getState().setTokens({ access: 'a', refresh: 'r' })
    useAuthStore.getState().setUser(rfEngineer)

    renderProtected('/restricted')

    expect(screen.getByText('Protected Content')).toBeInTheDocument()
  })

  it('redirects away when the user role is not in allowedRoles', () => {
    useAuthStore.getState().setTokens({ access: 'a', refresh: 'r' })
    useAuthStore.getState().setUser(rfEngineer)

    renderProtected('/restricted', ['executive'])

    expect(screen.queryByText('Protected Content')).not.toBeInTheDocument()
  })

  it('renders children when the user role is in allowedRoles', () => {
    useAuthStore.getState().setTokens({ access: 'a', refresh: 'r' })
    useAuthStore.getState().setUser(rfEngineer)

    renderProtected('/restricted', ['rf_engineer', 'noc_engineer'])

    expect(screen.getByText('Protected Content')).toBeInTheDocument()
  })
})
