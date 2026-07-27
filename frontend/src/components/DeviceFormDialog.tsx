import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Alert, Button, Dialog, DialogActions, DialogContent, DialogTitle, MenuItem, Stack, TextField } from '@mui/material'
import { useEffect, useState } from 'react'
import { createDevice, updateDevice, type Device, type DeviceHardwareModel, type DeviceRole, type DeviceStatus } from '@/api/devices'
import { fetchSectors } from '@/api/towers'

interface DeviceFormDialogProps {
  open: boolean
  device: Device | null
  onClose: () => void
}

const HARDWARE_MODELS: DeviceHardwareModel[] = [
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
const DEVICE_ROLES: DeviceRole[] = ['access_point', 'station', 'backhaul', 'switch']
const DEVICE_STATUSES: DeviceStatus[] = ['online', 'offline', 'unknown', 'decommissioned']

export function DeviceFormDialog({ open, device, onClose }: DeviceFormDialogProps) {
  const isEdit = device !== null
  const [name, setName] = useState('')
  const [sectorId, setSectorId] = useState<number | ''>('')
  const [hardwareModel, setHardwareModel] = useState<DeviceHardwareModel>('other')
  const [role, setRole] = useState<DeviceRole>('access_point')
  const [macAddress, setMacAddress] = useState('')
  const [ipAddress, setIpAddress] = useState('')
  const [status, setStatus] = useState<DeviceStatus>('unknown')
  const queryClient = useQueryClient()

  const sectorsQuery = useQuery({ queryKey: ['towers', 'sectors'], queryFn: fetchSectors })

  useEffect(() => {
    if (!open) return
    setName(device?.name ?? '')
    setSectorId(device?.sector ?? '')
    setHardwareModel(device?.hardware_model ?? 'other')
    setRole(device?.role ?? 'access_point')
    setMacAddress(device?.mac_address ?? '')
    setIpAddress(device?.ip_address ?? '')
    setStatus(device?.status ?? 'unknown')
  }, [open, device])

  const mutation = useMutation({
    mutationFn: () => {
      const body = {
        name,
        sector: sectorId === '' ? null : sectorId,
        hardware_model: hardwareModel,
        role,
        mac_address: macAddress || null,
        ip_address: ipAddress || null,
        ...(isEdit ? { status } : {}),
      }
      return isEdit ? updateDevice(device.id, body) : createDevice(body)
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['devices'] })
      onClose()
    },
  })

  function handleClose() {
    mutation.reset()
    onClose()
  }

  return (
    <Dialog open={open} onClose={handleClose} maxWidth="sm" fullWidth>
      <DialogTitle>{isEdit ? `Edit ${device.name}` : 'Add Device'}</DialogTitle>
      <DialogContent>
        <Stack spacing={2} sx={{ mt: 1 }}>
          <TextField label="Name" value={name} onChange={(e) => setName(e.target.value)} required fullWidth />

          <TextField
            select
            label="Sector"
            value={sectorId}
            onChange={(e) => setSectorId(e.target.value === '' ? '' : Number(e.target.value))}
            disabled={sectorsQuery.isLoading}
            fullWidth
          >
            <MenuItem value="">Unassigned</MenuItem>
            {sectorsQuery.data?.results.map((sector) => (
              <MenuItem key={sector.id} value={sector.id}>
                {sector.tower_site_name} / {sector.name}
              </MenuItem>
            ))}
          </TextField>

          <TextField
            select
            label="Hardware model"
            value={hardwareModel}
            onChange={(e) => setHardwareModel(e.target.value as DeviceHardwareModel)}
            fullWidth
          >
            {HARDWARE_MODELS.map((m) => (
              <MenuItem key={m} value={m}>
                {m.replace(/_/g, ' ')}
              </MenuItem>
            ))}
          </TextField>

          <TextField select label="Role" value={role} onChange={(e) => setRole(e.target.value as DeviceRole)} fullWidth>
            {DEVICE_ROLES.map((r) => (
              <MenuItem key={r} value={r}>
                {r.replace(/_/g, ' ')}
              </MenuItem>
            ))}
          </TextField>

          <TextField label="MAC address" value={macAddress} onChange={(e) => setMacAddress(e.target.value)} fullWidth />
          <TextField label="IP address" value={ipAddress} onChange={(e) => setIpAddress(e.target.value)} fullWidth />

          {isEdit && (
            <TextField select label="Status" value={status} onChange={(e) => setStatus(e.target.value as DeviceStatus)} fullWidth>
              {DEVICE_STATUSES.map((s) => (
                <MenuItem key={s} value={s}>
                  {s}
                </MenuItem>
              ))}
            </TextField>
          )}

          {mutation.isError && <Alert severity="error">{(mutation.error as Error).message}</Alert>}
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={handleClose}>Cancel</Button>
        <Button variant="contained" onClick={() => mutation.mutate()} disabled={mutation.isPending || !name}>
          {mutation.isPending ? 'Saving…' : isEdit ? 'Save' : 'Create'}
        </Button>
      </DialogActions>
    </Dialog>
  )
}
