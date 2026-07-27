import { apiClient } from '@/api/client'
import type { CurrentUser, FieldErrors, LoginRequest, LoginResponse } from './types'

const baseUrl = import.meta.env.VITE_API_BASE_URL as string

export class LoginError extends Error {
  fieldErrors: FieldErrors

  constructor(fieldErrors: FieldErrors) {
    super('Login failed')
    this.fieldErrors = fieldErrors
  }
}

/**
 * Raw `fetch`, not `apiClient`: no access token exists yet at login time,
 * and the MFA-required/invalid-credentials error shapes need direct
 * access to the response body (see `LoginError`).
 */
export async function login(credentials: LoginRequest): Promise<LoginResponse> {
  const response = await fetch(`${baseUrl}/api/v1/auth/token/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(credentials),
  })
  if (!response.ok) {
    const errors = (await response.json().catch(() => ({}))) as FieldErrors
    throw new LoginError(errors)
  }
  return response.json() as Promise<LoginResponse>
}

/**
 * `/auth/me/` is a plain `APIView` with no `serializer_class` DRF can
 * introspect, so `openapi-typescript` generates an empty response body
 * for it (see `src/auth/types.ts`) — the cast below is a deliberate,
 * documented assertion, not a type-safety gap that codegen missed.
 */
export async function fetchCurrentUser(): Promise<CurrentUser> {
  const { data, error, response } = await apiClient.GET('/api/v1/auth/me/')
  if (error || !response.ok) {
    throw new Error('Failed to fetch current user')
  }
  return data as unknown as CurrentUser
}

export async function logout(refreshToken: string): Promise<void> {
  await apiClient.POST('/api/v1/auth/logout/', {
    body: { refresh: refreshToken } as never,
  })
}
