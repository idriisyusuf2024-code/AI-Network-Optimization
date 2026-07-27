import { apiClient } from './client'
import type { MarkAllReadResponse, Notification, NotificationSeverity, NotificationType } from '@/notifications/types'

export interface NotificationFilters {
  notification_type?: NotificationType
  severity?: NotificationSeverity
  is_read?: boolean
}

/**
 * `notifications_list`'s generated query-param type only lists
 * `ordering`/`page`/`search` — the `NotificationFilter` FilterSet fields
 * (`notification_type`/`severity`/`is_read`) exist and work server-side
 * but drf-spectacular didn't pick them up into the schema. Cast rather
 * than hand-typing the whole response (which IS correct).
 */
export async function fetchNotifications(filters: NotificationFilters = {}) {
  const { data, error, response } = await apiClient.GET('/api/v1/notifications/', {
    params: { query: filters as never },
  })
  if (error || !response.ok) {
    throw new Error('Failed to fetch notifications')
  }
  return data
}

/**
 * The path param is typed `string` here (unlike `id: number` on every
 * other detail-action path in this project) — a drf-spectacular quirk
 * on this particular custom `@action` route, not a real API difference;
 * the URL segment is a string either way at the HTTP level.
 */
export async function markNotificationRead(id: number): Promise<Notification> {
  const { data, error, response } = await apiClient.PATCH('/api/v1/notifications/{id}/mark-read/', {
    params: { path: { id: String(id) } },
  })
  if (error || !response.ok) {
    throw new Error('Failed to mark notification as read')
  }
  return data
}

export async function markAllNotificationsRead(): Promise<MarkAllReadResponse> {
  const { data, error, response } = await apiClient.POST('/api/v1/notifications/mark-all-read/')
  if (error || !response.ok) {
    throw new Error('Failed to mark all notifications as read')
  }
  return data as unknown as MarkAllReadResponse
}
