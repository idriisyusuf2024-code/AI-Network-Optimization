import { beforeEach, describe, expect, it } from 'vitest'
import { useAuthStore } from './store'
import type { CurrentUser, LoginResponse } from './types'

const tokens: LoginResponse = { access: 'access-token', refresh: 'refresh-token' }
const user: CurrentUser = {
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

beforeEach(() => {
  useAuthStore.getState().clear()
})

describe('useAuthStore', () => {
  it('starts with no session', () => {
    const state = useAuthStore.getState()
    expect(state.accessToken).toBeNull()
    expect(state.refreshToken).toBeNull()
    expect(state.user).toBeNull()
  })

  it('setTokens stores both access and refresh tokens', () => {
    useAuthStore.getState().setTokens(tokens)
    expect(useAuthStore.getState().accessToken).toBe('access-token')
    expect(useAuthStore.getState().refreshToken).toBe('refresh-token')
  })

  it('setUser stores the current user', () => {
    useAuthStore.getState().setUser(user)
    expect(useAuthStore.getState().user).toEqual(user)
  })

  it('clear wipes tokens and user', () => {
    useAuthStore.getState().setTokens(tokens)
    useAuthStore.getState().setUser(user)

    useAuthStore.getState().clear()

    const state = useAuthStore.getState()
    expect(state.accessToken).toBeNull()
    expect(state.refreshToken).toBeNull()
    expect(state.user).toBeNull()
  })

  it('setHydrating toggles the hydration flag', () => {
    useAuthStore.getState().setHydrating(false)
    expect(useAuthStore.getState().isHydrating).toBe(false)
  })
})
