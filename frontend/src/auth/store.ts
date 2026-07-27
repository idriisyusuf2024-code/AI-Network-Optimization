import { create } from 'zustand'
import { persist } from 'zustand/middleware'
import type { CurrentUser, LoginResponse } from './types'

interface AuthState {
  accessToken: string | null
  refreshToken: string | null
  user: CurrentUser | null
  /** True until the app has tried to silently rehydrate a session from a persisted refresh token on boot. */
  isHydrating: boolean
  setTokens: (tokens: LoginResponse) => void
  setUser: (user: CurrentUser) => void
  clear: () => void
  setHydrating: (value: boolean) => void
}

export const useAuthStore = create<AuthState>()(
  persist(
    (set) => ({
      accessToken: null,
      refreshToken: null,
      user: null,
      isHydrating: true,
      setTokens: (tokens) => set({ accessToken: tokens.access, refreshToken: tokens.refresh }),
      setUser: (user) => set({ user }),
      clear: () => set({ accessToken: null, refreshToken: null, user: null }),
      setHydrating: (value) => set({ isHydrating: value }),
    }),
    {
      name: 'awnos-auth',
      // Only the refresh token survives a reload — the access token and
      // user profile are re-derived via a silent refresh + /auth/me/ call
      // on boot (see useAuthBootstrap), never trusted from stale storage.
      partialize: (state) => ({ refreshToken: state.refreshToken }),
    },
  ),
)

export function isAuthenticated(): boolean {
  return useAuthStore.getState().accessToken !== null && useAuthStore.getState().user !== null
}
