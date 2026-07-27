import { useMutation } from '@tanstack/react-query'
import { useNavigate } from 'react-router'
import { fetchCurrentUser, login as loginRequest, logout as logoutRequest } from './api'
import { useAuthStore } from './store'
import type { LoginRequest } from './types'

export function useLogin() {
  const setTokens = useAuthStore((s) => s.setTokens)
  const setUser = useAuthStore((s) => s.setUser)
  const navigate = useNavigate()

  return useMutation({
    mutationFn: async (credentials: LoginRequest) => {
      const tokens = await loginRequest(credentials)
      setTokens(tokens)
      const user = await fetchCurrentUser()
      setUser(user)
      return user
    },
    onSuccess: () => navigate('/'),
  })
}

export function useLogout() {
  const refreshToken = useAuthStore((s) => s.refreshToken)
  const clear = useAuthStore((s) => s.clear)
  const navigate = useNavigate()

  return async () => {
    if (refreshToken) {
      try {
        await logoutRequest(refreshToken)
      } catch {
        // Best-effort — clear the local session regardless of server-side outcome.
      }
    }
    clear()
    navigate('/login', { replace: true })
  }
}
