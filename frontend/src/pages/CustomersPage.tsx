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
import { deleteSubscriber, fetchSubscribers, type Subscriber, type SubscriberFilters, type SubscriberStatus } from '@/api/customers'
import { hasRole, WRITE_CAPABLE_ROLES } from '@/auth/permissions'
import { useAuthStore } from '@/auth/store'
import { ConfirmDeleteDialog } from '@/components/ConfirmDeleteDialog'
import { SubscriberFormDialog } from '@/components/SubscriberFormDialog'

const STATUS_OPTIONS: SubscriberStatus[] = ['active', 'suspended', 'cancelled', 'pending_install']

const STATUS_COLOR: Record<string, 'success' | 'warning' | 'default' | 'error'> = {
  active: 'success',
  suspended: 'warning',
  cancelled: 'error',
  pending_install: 'default',
}

export function CustomersPage() {
  const user = useAuthStore((s) => s.user)
  const canWrite = hasRole(user?.role, WRITE_CAPABLE_ROLES)
  const [filters, setFilters] = useState<SubscriberFilters>({})
  const [formSubscriber, setFormSubscriber] = useState<Subscriber | null | undefined>(undefined)
  const [deleteTarget, setDeleteTarget] = useState<Subscriber | null>(null)
  const queryClient = useQueryClient()

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ['subscribers', filters],
    queryFn: () => fetchSubscribers(filters),
  })

  const deleteMutation = useMutation({
    mutationFn: (id: number) => deleteSubscriber(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['subscribers'] })
      setDeleteTarget(null)
    },
  })

  if (isLoading) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', mt: 8 }}>
        <CircularProgress />
      </Box>
    )
  }

  if (isError || !data) {
    return <Alert severity="error">Failed to load subscribers: {(error as Error)?.message}</Alert>
  }

  return (
    <Box>
      <Stack direction="row" sx={{ mb: 2, justifyContent: 'space-between', alignItems: 'center' }}>
        <Typography variant="h5">Customers</Typography>
        {canWrite && (
          <Button variant="contained" onClick={() => setFormSubscriber(null)}>
            Add Subscriber
          </Button>
        )}
      </Stack>

      <Stack direction="row" spacing={2} sx={{ mb: 2 }}>
        <TextField
          size="small"
          label="Search"
          value={filters.search ?? ''}
          onChange={(e) => setFilters((f) => ({ ...f, search: e.target.value || undefined }))}
          sx={{ minWidth: 220 }}
        />
        <TextField
          select
          size="small"
          label="Status"
          value={filters.status ?? ''}
          onChange={(e) => setFilters((f) => ({ ...f, status: (e.target.value || undefined) as never }))}
          sx={{ minWidth: 180 }}
        >
          <MenuItem value="">All</MenuItem>
          {STATUS_OPTIONS.map((s) => (
            <MenuItem key={s} value={s}>
              {s.replace(/_/g, ' ')}
            </MenuItem>
          ))}
        </TextField>
      </Stack>

      <TableContainer component={Paper}>
        <Table size="small">
          <TableHead>
            <TableRow>
              <TableCell>Account #</TableCell>
              <TableCell>Name</TableCell>
              <TableCell>Sector</TableCell>
              <TableCell>Device</TableCell>
              <TableCell>Plan</TableCell>
              <TableCell>Status</TableCell>
              <TableCell>Installed</TableCell>
              {canWrite && <TableCell>Actions</TableCell>}
            </TableRow>
          </TableHead>
          <TableBody>
            {data.results.length === 0 && (
              <TableRow>
                <TableCell colSpan={canWrite ? 8 : 7}>
                  <Typography variant="body2" color="text.secondary">
                    No subscribers match these filters.
                  </Typography>
                </TableCell>
              </TableRow>
            )}
            {data.results.map((subscriber) => (
              <TableRow key={subscriber.id}>
                <TableCell>{subscriber.account_number}</TableCell>
                <TableCell>{subscriber.full_name}</TableCell>
                <TableCell>{subscriber.sector_name || '—'}</TableCell>
                <TableCell>{subscriber.device_name || '—'}</TableCell>
                <TableCell>{subscriber.plan_name || '—'}</TableCell>
                <TableCell>
                  <Chip
                    label={(subscriber.status ?? 'active').replace(/_/g, ' ')}
                    color={STATUS_COLOR[subscriber.status ?? 'active'] ?? 'default'}
                    size="small"
                  />
                </TableCell>
                <TableCell>{subscriber.installed_at ?? '—'}</TableCell>
                {canWrite && (
                  <TableCell>
                    <Stack direction="row" spacing={1}>
                      <Button size="small" onClick={() => setFormSubscriber(subscriber)}>
                        Edit
                      </Button>
                      <Button size="small" color="error" onClick={() => setDeleteTarget(subscriber)}>
                        Delete
                      </Button>
                    </Stack>
                  </TableCell>
                )}
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>

      {formSubscriber !== undefined && (
        <SubscriberFormDialog open subscriber={formSubscriber} onClose={() => setFormSubscriber(undefined)} />
      )}

      <ConfirmDeleteDialog
        open={deleteTarget !== null}
        title="Delete subscriber"
        description={`Delete "${deleteTarget?.full_name}"? This cannot be undone.`}
        isPending={deleteMutation.isPending}
        onConfirm={() => deleteTarget && deleteMutation.mutate(deleteTarget.id)}
        onClose={() => setDeleteTarget(null)}
      />
    </Box>
  )
}
