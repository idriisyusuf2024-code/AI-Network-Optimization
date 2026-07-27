/**
 * Hand-typed auth contracts. The backend's login/me/logout endpoints are
 * plain DRF `APIView`s (not `ModelViewSet`s with a `serializer_class`),
 * so `openapi-typescript` can't infer their request/response shapes from
 * the schema (see `src/api/schema.d.ts` — these operations generate as
 * empty stubs). Confirmed instead by reading the actual backend code:
 * `apps/accounts/views.py::TokenObtainView`, `apps/accounts/serializers.py`
 * `::TokenObtainSerializer`/`UserSerializer`.
 */

export const ROLES = [
  'super_admin',
  'administrator',
  'noc_engineer',
  'rf_engineer',
  'operations',
  'read_only',
  'executive',
] as const

export type Role = (typeof ROLES)[number]

export interface LoginRequest {
  username: string
  password: string
  otp_token?: string
}

export interface LoginResponse {
  access: string
  refresh: string
}

export interface CurrentUser {
  id: number
  username: string
  email: string
  first_name: string
  last_name: string
  role: Role
  phone_number: string
  is_active: boolean
  is_mfa_required: boolean
  date_joined: string
  last_login: string | null
}

/** Shape of a DRF ValidationError body — field name -> list of messages. */
export type FieldErrors = Record<string, string[]>

export function mfaRequired(errors: FieldErrors | null): boolean {
  return Boolean(errors?.otp_token)
}
