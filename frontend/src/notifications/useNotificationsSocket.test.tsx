import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderHook } from '@testing-library/react'
import { act } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { useAuthStore } from '@/auth/store'
import { useNotificationsSocket } from './useNotificationsSocket'

class MockWebSocket {
  static instances: MockWebSocket[] = []
  url: string
  onmessage: ((event: { data: string }) => void) | null = null
  onclose: (() => void) | null = null
  closed = false

  constructor(url: string) {
    this.url = url
    MockWebSocket.instances.push(this)
  }

  close() {
    this.closed = true
  }
}

function renderSocketHook(onMessage?: (message: unknown) => void) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const invalidateSpy = vi.spyOn(queryClient, 'invalidateQueries')
  const { result, unmount } = renderHook(() => useNotificationsSocket(onMessage), {
    wrapper: ({ children }) => <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>,
  })
  return { result, unmount, invalidateSpy }
}

beforeEach(() => {
  MockWebSocket.instances = []
  vi.stubGlobal('WebSocket', MockWebSocket)
  useAuthStore.getState().clear()
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.useRealTimers()
})

describe('useNotificationsSocket', () => {
  it('does not connect when there is no access token', () => {
    renderSocketHook()

    expect(MockWebSocket.instances).toHaveLength(0)
  })

  it('connects with the current access token in the URL', () => {
    useAuthStore.getState().setTokens({ access: 'abc123', refresh: 'r' })

    renderSocketHook()

    expect(MockWebSocket.instances).toHaveLength(1)
    expect(MockWebSocket.instances[0]?.url).toBe('ws://localhost:8000/ws/notifications/?token=abc123')
  })

  it('invalidates notification queries and forwards the message on notification.message', () => {
    useAuthStore.getState().setTokens({ access: 'abc123', refresh: 'r' })
    const onMessage = vi.fn()

    const { invalidateSpy } = renderSocketHook(onMessage)
    const payload = { type: 'notification.message', id: 1, title: 'Interference detected' }

    act(() => {
      MockWebSocket.instances[0]?.onmessage?.({ data: JSON.stringify(payload) })
    })

    expect(invalidateSpy).toHaveBeenCalledWith({ queryKey: ['notifications'] })
    expect(onMessage).toHaveBeenCalledWith(payload)
  })

  it('ignores messages that are not notification.message', () => {
    useAuthStore.getState().setTokens({ access: 'abc123', refresh: 'r' })
    const onMessage = vi.fn()

    const { invalidateSpy } = renderSocketHook(onMessage)

    act(() => {
      MockWebSocket.instances[0]?.onmessage?.({ data: JSON.stringify({ type: 'connection.established' }) })
    })

    expect(invalidateSpy).not.toHaveBeenCalled()
    expect(onMessage).not.toHaveBeenCalled()
  })

  it('reconnects after an unexpected close', () => {
    vi.useFakeTimers()
    useAuthStore.getState().setTokens({ access: 'abc123', refresh: 'r' })

    renderSocketHook()
    expect(MockWebSocket.instances).toHaveLength(1)

    act(() => {
      MockWebSocket.instances[0]?.onclose?.()
      vi.advanceTimersByTime(3000)
    })

    expect(MockWebSocket.instances).toHaveLength(2)
  })

  it('closes the socket on unmount without reconnecting', () => {
    vi.useFakeTimers()
    useAuthStore.getState().setTokens({ access: 'abc123', refresh: 'r' })

    const { unmount } = renderSocketHook()
    const socket = MockWebSocket.instances[0]
    unmount()

    act(() => {
      vi.advanceTimersByTime(5000)
    })

    expect(socket?.closed).toBe(true)
    expect(MockWebSocket.instances).toHaveLength(1)
  })
})
