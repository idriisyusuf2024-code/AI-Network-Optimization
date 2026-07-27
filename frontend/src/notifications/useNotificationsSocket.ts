import { useQueryClient } from '@tanstack/react-query'
import { useEffect } from 'react'
import { useAuthStore } from '@/auth/store'
import type { NotificationMessage } from './types'

const RECONNECT_DELAY_MS = 3000

/**
 * Connects to `ws://<VITE_WS_BASE_URL>/ws/notifications/?token=<access_token>`
 * whenever the user is authenticated. Reads the *latest* access token
 * from the store at connect time (not a value closed over when the
 * effect started), so a reconnect after the socket drops — which can
 * happen well after the effect first ran — naturally picks up a
 * refreshed token instead of retrying with a stale one.
 *
 * On an incoming `notification.message`, invalidates the `notifications`
 * query key — the same invalidate-on-change pattern already used after
 * every mutation elsewhere in this app, rather than hand-patching the
 * cache, since notification volume is low enough that a refetch is
 * cheap and avoids pagination/filter-mismatch bugs a manual splice could
 * introduce.
 */
export function useNotificationsSocket(onMessage?: (message: NotificationMessage) => void) {
  const accessToken = useAuthStore((s) => s.accessToken)
  const queryClient = useQueryClient()

  useEffect(() => {
    if (!accessToken) return

    let socket: WebSocket | null = null
    let reconnectTimer: ReturnType<typeof setTimeout> | null = null
    let stopped = false

    function connect() {
      const token = useAuthStore.getState().accessToken
      if (!token || stopped) return

      const wsBaseUrl = import.meta.env.VITE_WS_BASE_URL as string
      socket = new WebSocket(`${wsBaseUrl}/ws/notifications/?token=${token}`)

      socket.onmessage = (event) => {
        let data: { type?: string } & Partial<NotificationMessage>
        try {
          data = JSON.parse(event.data)
        } catch {
          return
        }
        if (data.type !== 'notification.message') return

        queryClient.invalidateQueries({ queryKey: ['notifications'] })
        onMessage?.(data as NotificationMessage)
      }

      socket.onclose = () => {
        if (stopped) return
        reconnectTimer = setTimeout(connect, RECONNECT_DELAY_MS)
      }
    }

    connect()

    return () => {
      stopped = true
      if (reconnectTimer) clearTimeout(reconnectTimer)
      socket?.close()
    }
    // `onMessage` is deliberately not a dependency — it's a UI-level
    // callback that may be recreated on every render; re-running this
    // effect (and reconnecting the socket) only when the token or query
    // client actually changes is the correct behavior here.
  }, [accessToken, queryClient])
}
