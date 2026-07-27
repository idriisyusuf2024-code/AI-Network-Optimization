import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  Alert,
  Box,
  Button,
  Chip,
  CircularProgress,
  MenuItem,
  Paper,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  TextField,
  Typography,
} from '@mui/material'
import { useState } from 'react'
import { fetchNotifications, markAllNotificationsRead, markNotificationRead, type NotificationFilters } from '@/api/notifications'
import { NOTIFICATION_SEVERITY_COLOR } from '@/notifications/types'

const TYPE_OPTIONS = ['rf_event', 'hardware_risk', 'recommendation_pending', 'job_pending_approval', 'job_failed'] as const
const SEVERITY_OPTIONS = ['info', 'warning', 'critical'] as const

export function NotificationsPage() {
  const [filters, setFilters] = useState<NotificationFilters>({})
  const queryClient = useQueryClient()

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ['notifications', 'list', filters],
    queryFn: () => fetchNotifications(filters),
  })

  function invalidate() {
    queryClient.invalidateQueries({ queryKey: ['notifications'] })
  }

  const markReadMutation = useMutation({ mutationFn: markNotificationRead, onSuccess: invalidate })
  const markAllReadMutation = useMutation({ mutationFn: markAllNotificationsRead, onSuccess: invalidate })

  if (isLoading) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', mt: 8 }}>
        <CircularProgress />
      </Box>
    )
  }

  if (isError || !data) {
    return <Alert severity="error">Failed to load notifications: {(error as Error)?.message}</Alert>
  }

  return (
    <Box>
      <Stack direction="row" sx={{ mb: 2, justifyContent: 'space-between', alignItems: 'center' }}>
        <Typography variant="h5">Notifications</Typography>
        <Button variant="outlined" onClick={() => markAllReadMutation.mutate()}>
          Mark all read
        </Button>
      </Stack>

      <Stack direction="row" spacing={2} sx={{ mb: 2 }}>
        <TextField
          select
          size="small"
          label="Status"
          value={filters.is_read === undefined ? '' : String(filters.is_read)}
          onChange={(e) =>
            setFilters((f) => ({
              ...f,
              is_read: e.target.value === '' ? undefined : e.target.value === 'true',
            }))
          }
          sx={{ minWidth: 140 }}
        >
          <MenuItem value="">All</MenuItem>
          <MenuItem value="false">Unread</MenuItem>
          <MenuItem value="true">Read</MenuItem>
        </TextField>
        <TextField
          select
          size="small"
          label="Type"
          value={filters.notification_type ?? ''}
          onChange={(e) => setFilters((f) => ({ ...f, notification_type: (e.target.value || undefined) as never }))}
          sx={{ minWidth: 220 }}
        >
          <MenuItem value="">All</MenuItem>
          {TYPE_OPTIONS.map((t) => (
            <MenuItem key={t} value={t}>
              {t.replace(/_/g, ' ')}
            </MenuItem>
          ))}
        </TextField>
        <TextField
          select
          size="small"
          label="Severity"
          value={filters.severity ?? ''}
          onChange={(e) => setFilters((f) => ({ ...f, severity: (e.target.value || undefined) as never }))}
          sx={{ minWidth: 140 }}
        >
          <MenuItem value="">All</MenuItem>
          {SEVERITY_OPTIONS.map((s) => (
            <MenuItem key={s} value={s}>
              {s}
            </MenuItem>
          ))}
        </TextField>
      </Stack>

      <TableContainer component={Paper}>
        <Table size="small">
          <TableHead>
            <TableRow>
              <TableCell>Type</TableCell>
              <TableCell>Severity</TableCell>
              <TableCell>Title</TableCell>
              <TableCell>Message</TableCell>
              <TableCell>Created At</TableCell>
              <TableCell>Actions</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {data.results.length === 0 && (
              <TableRow>
                <TableCell colSpan={6}>
                  <Typography variant="body2" color="text.secondary">
                    No notifications match these filters.
                  </Typography>
                </TableCell>
              </TableRow>
            )}
            {data.results.map((notification) => (
              <TableRow key={notification.id} sx={{ opacity: notification.is_read ? 0.6 : 1 }}>
                <TableCell>{notification.notification_type.replace(/_/g, ' ')}</TableCell>
                <TableCell>
                  <Chip
                    label={notification.severity}
                    color={NOTIFICATION_SEVERITY_COLOR[notification.severity]}
                    size="small"
                  />
                </TableCell>
                <TableCell>{notification.title}</TableCell>
                <TableCell>{notification.message}</TableCell>
                <TableCell>{new Date(notification.created_at).toLocaleString()}</TableCell>
                <TableCell>
                  {!notification.is_read && (
                    <Button size="small" onClick={() => markReadMutation.mutate(notification.id)}>
                      Mark read
                    </Button>
                  )}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>
    </Box>
  )
}
