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
import { deleteDevice, fetchDevices, type Device, type DeviceFilters, type DeviceHardwareModel, type DeviceStatus } from '@/api/devices'
import { hasRole, WRITE_CAPABLE_ROLES } from '@/auth/permissions'
import { useAuthStore } from '@/auth/store'
import { ConfirmDeleteDialog } from '@/components/ConfirmDeleteDialog'
import { DeviceFormDialog } from '@/components/DeviceFormDialog'

const HARDWARE_MODEL_OPTIONS: DeviceHardwareModel[] = [
  'rocket_prism_5ac',
  'rocket_m5',
  'rocket_m3',
  'litebeam',
  'nanobeam',
  'powerbeam',
  'airfiber',
  'edgeswitch',
  'other',
]
const STATUS_OPTIONS: DeviceStatus[] = ['online', 'offline', 'unknown', 'decommissioned']

const STATUS_COLOR: Record<string, 'success' | 'warning' | 'default' | 'error'> = {
  online: 'success',
  offline: 'error',
  unknown: 'default',
  decommissioned: 'default',
}

export function DevicesPage() {
  const user = useAuthStore((s) => s.user)
  const canWrite = hasRole(user?.role, WRITE_CAPABLE_ROLES)
  const [filters, setFilters] = useState<DeviceFilters>({})
  const [formDevice, setFormDevice] = useState<Device | null | undefined>(undefined)
  const [deleteTarget, setDeleteTarget] = useState<Device | null>(null)
  const queryClient = useQueryClient()

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ['devices', filters],
    queryFn: () => fetchDevices(filters),
  })

  const deleteMutation = useMutation({
    mutationFn: (id: number) => deleteDevice(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['devices'] })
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
    return <Alert severity="error">Failed to load devices: {(error as Error)?.message}</Alert>
  }

  return (
    <Box>
      <Stack direction="row" sx={{ mb: 2, justifyContent: 'space-between', alignItems: 'center' }}>
        <Typography variant="h5">Devices</Typography>
        {canWrite && (
          <Button variant="contained" onClick={() => setFormDevice(null)}>
            Add Device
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
          sx={{ minWidth: 160 }}
        >
          <MenuItem value="">All</MenuItem>
          {STATUS_OPTIONS.map((s) => (
            <MenuItem key={s} value={s}>
              {s}
            </MenuItem>
          ))}
        </TextField>
        <TextField
          select
          size="small"
          label="Hardware"
          value={filters.hardware_model ?? ''}
          onChange={(e) => setFilters((f) => ({ ...f, hardware_model: (e.target.value || undefined) as never }))}
          sx={{ minWidth: 200 }}
        >
          <MenuItem value="">All</MenuItem>
          {HARDWARE_MODEL_OPTIONS.map((m) => (
            <MenuItem key={m} value={m}>
              {m.replace(/_/g, ' ')}
            </MenuItem>
          ))}
        </TextField>
      </Stack>

      <TableContainer component={Paper}>
        <Table size="small">
          <TableHead>
            <TableRow>
              <TableCell>Name</TableCell>
              <TableCell>Tower / Sector</TableCell>
              <TableCell>Hardware</TableCell>
              <TableCell>Role</TableCell>
              <TableCell>Status</TableCell>
              <TableCell>IP</TableCell>
              <TableCell>MAC</TableCell>
              <TableCell>Last Seen</TableCell>
              {canWrite && <TableCell>Actions</TableCell>}
            </TableRow>
          </TableHead>
          <TableBody>
            {data.results.length === 0 && (
              <TableRow>
                <TableCell colSpan={canWrite ? 9 : 8}>
                  <Typography variant="body2" color="text.secondary">
                    No devices match these filters.
                  </Typography>
                </TableCell>
              </TableRow>
            )}
            {data.results.map((device) => (
              <TableRow key={device.id}>
                <TableCell>{device.name}</TableCell>
                <TableCell>
                  {device.tower_site_name ? `${device.tower_site_name} / ${device.sector_name}` : '—'}
                </TableCell>
                <TableCell>{(device.hardware_model ?? 'other').replace(/_/g, ' ')}</TableCell>
                <TableCell>{(device.role ?? 'access_point').replace(/_/g, ' ')}</TableCell>
                <TableCell>
                  <Chip label={device.status ?? 'unknown'} color={STATUS_COLOR[device.status ?? 'unknown'] ?? 'default'} size="small" />
                </TableCell>
                <TableCell>{device.ip_address ?? '—'}</TableCell>
                <TableCell>{device.mac_address ?? '—'}</TableCell>
                <TableCell>{device.last_seen_at ? new Date(device.last_seen_at).toLocaleString() : 'Never'}</TableCell>
                {canWrite && (
                  <TableCell>
                    <Stack direction="row" spacing={1}>
                      <Button size="small" onClick={() => setFormDevice(device)}>
                        Edit
                      </Button>
                      <Button size="small" color="error" onClick={() => setDeleteTarget(device)}>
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

      {formDevice !== undefined && (
        <DeviceFormDialog open device={formDevice} onClose={() => setFormDevice(undefined)} />
      )}

      <ConfirmDeleteDialog
        open={deleteTarget !== null}
        title="Delete device"
        description={`Delete "${deleteTarget?.name}"? This cannot be undone.`}
        isPending={deleteMutation.isPending}
        onConfirm={() => deleteTarget && deleteMutation.mutate(deleteTarget.id)}
        onClose={() => setDeleteTarget(null)}
      />
    </Box>
  )
}
