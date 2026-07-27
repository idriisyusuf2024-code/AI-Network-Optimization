import type { Role } from './types'

/**
 * Mirrors the backend's `apps.accounts.rbac` role groupings exactly
 * (`IsRFEngineerOrAbove`, `IsNOCOrAbove`) — kept here as the one shared
 * place every page's per-action role check reads from, instead of each
 * page re-deriving its own array inline.
 */
export const RF_ENGINEER_OR_ABOVE: Role[] = ['super_admin', 'administrator', 'rf_engineer']
export const NOC_OR_ABOVE: Role[] = ['super_admin', 'administrator', 'noc_engineer']
export const EXECUTIVE_OR_ABOVE: Role[] = ['super_admin', 'administrator', 'executive']

/** Mirrors the backend's `HasRole(SUPER_ADMIN, ADMINISTRATOR, NOC_ENGINEER, EXECUTIVE)` on `/reports/generate/`. */
export const CAN_GENERATE_REPORTS: Role[] = ['super_admin', 'administrator', 'noc_engineer', 'executive']

/** Mirrors the backend's `apps.accounts.rbac.WRITE_CAPABLE_ROLES` — gates create/update/delete on devices and subscribers. */
export const WRITE_CAPABLE_ROLES: Role[] = ['super_admin', 'administrator', 'noc_engineer', 'rf_engineer', 'operations']

/** Mirrors the backend's `_CanRunAIAnalysis = HasRole(SUPER_ADMIN, ADMINISTRATOR, NOC_ENGINEER, RF_ENGINEER)` on `/dashboard/analyze/`. */
export const CAN_RUN_AI_ANALYSIS: Role[] = ['super_admin', 'administrator', 'noc_engineer', 'rf_engineer']

export function hasRole(role: Role | undefined | null, allowed: Role[]): boolean {
  return !!role && allowed.includes(role)
}
