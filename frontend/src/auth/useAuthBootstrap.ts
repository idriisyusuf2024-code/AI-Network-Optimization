import { useEffect } from 'react'
import { refreshAccessToken } from '@/api/client'
import { fetchCurrentUser } from './api'
import { useAuthStore } from './store'

/**
 * Runs once at app boot: the store only persists the refresh token across
 * reloads (see `store.ts`), so a fresh page load has a refresh token but
 * no access token/user yet. This silently exchanges the refresh token for
 * a new session before the app renders anything auth-gated, so a reload
 * doesn't bounce an already-logged-in user back to `/login`.
 *
 * Reuses `refreshAccessToken` from `src/api/client.ts` rather than its own
 * fetch call — that function de-dupes concurrent refresh attempts via a
 * module-level promise, which matters here because React StrictMode
 * double-invokes effects in dev, and refresh-token rotation blacklists
 * the token after first use (two independent, un-de-duped calls would
 * race and one would fail).
 */
export function useAuthBootstrap() {
  useEffect(() => {
    const { refreshToken, setUser, setHydrating } = useAuthStore.getState()

    if (!refreshToken) {
      setHydrating(false)
      return
    }

    ;(async () => {
      try {
        const accessToken = await refreshAccessToken()
        if (!accessToken) return
        const user = await fetchCurrentUser()
        setUser(user)
      } finally {
        setHydrating(false)
      }
    })()
  }, [])
}
