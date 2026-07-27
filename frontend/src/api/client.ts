import createClient from 'openapi-fetch'
import type { paths } from './schema'
import { useAuthStore } from '@/auth/store'

// The bare origin — `paths` (from the generated schema) already carries
// the full `/api/v1/...` prefix on every key, so `baseUrl` must NOT
// repeat it or every request doubles up to `/api/v1/api/v1/...`.
const baseUrl = import.meta.env.VITE_API_BASE_URL as string

export const apiClient = createClient<paths>({ baseUrl })

/**
 * Refresh-token rotation is enabled backend-side (`ROTATE_REFRESH_TOKENS`
 * + `BLACKLIST_AFTER_ROTATION`), so a successful refresh returns a NEW
 * refresh token too — the old one is blacklisted after first use. Both
 * must be stored, or the next refresh attempt fails.
 *
 * Uses a plain `fetch`, not `apiClient`, deliberately: `apiClient` carries
 * the 401-triggers-refresh middleware below, and reusing it here would
 * recurse the moment the refresh token itself is invalid/expired.
 *
 * Exported (not module-private) so `useAuthBootstrap`'s silent boot-time
 * refresh shares this exact function — including the `refreshPromise`
 * de-dupe below — rather than duplicating the fetch logic. Without that
 * de-dupe, React StrictMode's dev-only double-effect-invoke fires two
 * concurrent refresh calls on boot; caught during live browser
 * verification (both happened to 200 here, but it's a real race given
 * refresh-token rotation blacklists the token after first use).
 */
let refreshPromise: Promise<string | null> | null = null

export async function refreshAccessToken(): Promise<string | null> {
  const { refreshToken, setTokens, clear } = useAuthStore.getState()
  if (!refreshToken) return null

  if (!refreshPromise) {
    refreshPromise = (async () => {
      try {
        const response = await fetch(`${baseUrl}/api/v1/auth/token/refresh/`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ refresh: refreshToken }),
        })
        if (!response.ok) {
          clear()
          return null
        }
        const data = (await response.json()) as { access: string; refresh: string }
        setTokens(data)
        return data.access
      } catch {
        clear()
        return null
      } finally {
        refreshPromise = null
      }
    })()
  }
  return refreshPromise
}

apiClient.use({
  onRequest({ request }) {
    const { accessToken } = useAuthStore.getState()
    if (accessToken) {
      request.headers.set('Authorization', `Bearer ${accessToken}`)
    }
    return request
  },
  async onResponse({ request, response }) {
    if (response.status !== 401) return response

    const newAccessToken = await refreshAccessToken()
    if (!newAccessToken) return response

    const retryHeaders = new Headers(request.headers)
    retryHeaders.set('Authorization', `Bearer ${newAccessToken}`)
    return fetch(new Request(request, { headers: retryHeaders }))
  },
})
