import type { components } from '@/api/schema'

/**
 * `NotificationViewSet` is a real `ModelViewSet` DRF can introspect, so
 * these are the actual generated schema types — no hand-typing needed
 * for the shape itself.
 */
export type Notification = components['schemas']['Notification']
export type NotificationType = components['schemas']['NotificationTypeEnum']
export type NotificationSeverity = components['schemas']['NotificationSeverityEnum']

/**
 * `mark-all-read`'s generated response type says `Notification`, but
 * `apps/notifications/views.py::NotificationViewSet.mark_all_read`
 * actually returns `{"marked_read": <int>}` — no response serializer was
 * declared for this custom action, so drf-spectacular fell back to the
 * viewset's default. Hand-typed instead, confirmed by reading the view
 * directly.
 */
export interface MarkAllReadResponse {
  marked_read: number
}

/**
 * The WebSocket push payload — entirely outside OpenAPI's scope (it's
 * not a REST response, so `openapi-typescript` never sees it). Shape
 * confirmed by reading `apps/notifications/services.py::_broadcast()`
 * directly.
 */
export interface NotificationMessage {
  type: 'notification.message'
  id: number
  notification_type: NotificationType
  severity: NotificationSeverity
  title: string
  message: string
  resource_type: string
  resource_id: string
  created_at: string
}

export const NOTIFICATION_SEVERITY_COLOR: Record<NotificationSeverity, 'info' | 'warning' | 'error'> = {
  info: 'info',
  warning: 'warning',
  critical: 'error',
}
