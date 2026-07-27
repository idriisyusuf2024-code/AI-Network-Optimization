import NotificationsIcon from '@mui/icons-material/Notifications'
import {
  Badge,
  Box,
  Button,
  CircularProgress,
  Divider,
  IconButton,
  List,
  ListItemButton,
  ListItemText,
  Popover,
  Snackbar,
  Stack,
  Tooltip,
  Typography,
} from '@mui/material'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { useNavigate } from 'react-router'
import { fetchNotifications, markAllNotificationsRead, markNotificationRead } from '@/api/notifications'
import { NOTIFICATION_SEVERITY_COLOR, type NotificationMessage } from '@/notifications/types'
import { useNotificationsSocket } from '@/notifications/useNotificationsSocket'

export function NotificationBell() {
  const [anchorEl, setAnchorEl] = useState<HTMLElement | null>(null)
  const [toast, setToast] = useState<string | null>(null)
  const navigate = useNavigate()
  const queryClient = useQueryClient()

  useNotificationsSocket((message: NotificationMessage) => setToast(message.title))

  const { data, isLoading } = useQuery({
    queryKey: ['notifications', 'unread'],
    queryFn: () => fetchNotifications({ is_read: false }),
  })

  function invalidate() {
    queryClient.invalidateQueries({ queryKey: ['notifications'] })
  }

  const markReadMutation = useMutation({ mutationFn: markNotificationRead, onSuccess: invalidate })
  const markAllReadMutation = useMutation({ mutationFn: markAllNotificationsRead, onSuccess: invalidate })

  const unreadCount = data?.count ?? 0
  const items = data?.results.slice(0, 10) ?? []

  return (
    <>
      <Tooltip title="Notifications">
        <IconButton color="inherit" onClick={(e) => setAnchorEl(e.currentTarget)}>
          <Badge badgeContent={unreadCount} color="error" max={99}>
            <NotificationsIcon />
          </Badge>
        </IconButton>
      </Tooltip>

      <Popover
        open={Boolean(anchorEl)}
        anchorEl={anchorEl}
        onClose={() => setAnchorEl(null)}
        anchorOrigin={{ vertical: 'bottom', horizontal: 'right' }}
        transformOrigin={{ vertical: 'top', horizontal: 'right' }}
      >
        <Box sx={{ width: 360 }}>
          <Stack direction="row" sx={{ p: 1.5, justifyContent: 'space-between', alignItems: 'center' }}>
            <Typography variant="subtitle2">Notifications</Typography>
            <Button size="small" onClick={() => markAllReadMutation.mutate()} disabled={unreadCount === 0}>
              Mark all read
            </Button>
          </Stack>
          <Divider />

          {isLoading && (
            <Box sx={{ display: 'flex', justifyContent: 'center', p: 2 }}>
              <CircularProgress size={20} />
            </Box>
          )}

          {!isLoading && items.length === 0 && (
            <Typography variant="body2" color="text.secondary" sx={{ p: 2 }}>
              No unread notifications.
            </Typography>
          )}

          <List dense sx={{ maxHeight: 400, overflowY: 'auto' }}>
            {items.map((notification) => (
              <ListItemButton key={notification.id} onClick={() => markReadMutation.mutate(notification.id)}>
                <ListItemText
                  primary={notification.title}
                  secondary={new Date(notification.created_at).toLocaleString()}
                  slotProps={{
                    primary: {
                      color: `${NOTIFICATION_SEVERITY_COLOR[notification.severity]}.main`,
                      sx: { fontWeight: 600 },
                    },
                  }}
                />
              </ListItemButton>
            ))}
          </List>

          <Divider />
          <Box sx={{ p: 1 }}>
            <Button
              fullWidth
              size="small"
              onClick={() => {
                setAnchorEl(null)
                navigate('/notifications')
              }}
            >
              View all
            </Button>
          </Box>
        </Box>
      </Popover>

      <Snackbar open={Boolean(toast)} autoHideDuration={5000} onClose={() => setToast(null)} message={toast} />
    </>
  )
}
