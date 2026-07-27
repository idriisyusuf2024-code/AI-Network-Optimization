import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Alert, Button, Dialog, DialogActions, DialogContent, DialogTitle, MenuItem, Stack, TextField } from '@mui/material'
import { useEffect, useState } from 'react'
import { createSubscriber, updateSubscriber, type Subscriber, type SubscriberStatus } from '@/api/customers'
import { fetchDevices } from '@/api/devices'
import { fetchSectors } from '@/api/towers'

interface SubscriberFormDialogProps {
  open: boolean
  subscriber: Subscriber | null
  onClose: () => void
}

const SUBSCRIBER_STATUSES: SubscriberStatus[] = ['active', 'suspended', 'cancelled', 'pending_install']

export function SubscriberFormDialog({ open, subscriber, onClose }: SubscriberFormDialogProps) {
  const isEdit = subscriber !== null
  const [accountNumber, setAccountNumber] = useState('')
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [phoneNumber, setPhoneNumber] = useState('')
  const [serviceAddress, setServiceAddress] = useState('')
  const [sectorId, setSectorId] = useState<number | ''>('')
  const [deviceId, setDeviceId] = useState<number | ''>('')
  const [planName, setPlanName] = useState('')
  const [status, setStatus] = useState<SubscriberStatus>('active')
  const queryClient = useQueryClient()

  const sectorsQuery = useQuery({ queryKey: ['towers', 'sectors'], queryFn: fetchSectors })
  const devicesQuery = useQuery({ queryKey: ['devices', {}], queryFn: () => fetchDevices() })

  useEffect(() => {
    if (!open) return
    setAccountNumber(subscriber?.account_number ?? '')
    setFullName(subscriber?.full_name ?? '')
    setEmail(subscriber?.email ?? '')
    setPhoneNumber(subscriber?.phone_number ?? '')
    setServiceAddress(subscriber?.service_address ?? '')
    setSectorId(subscriber?.sector ?? '')
    setDeviceId(subscriber?.device ?? '')
    setPlanName(subscriber?.plan_name ?? '')
    setStatus(subscriber?.status ?? 'active')
  }, [open, subscriber])

  const devicesInSector = devicesQuery.data?.results.filter((d) => sectorId === '' || d.sector === sectorId) ?? []

  const mutation = useMutation({
    mutationFn: () => {
      const body = {
        account_number: accountNumber,
        full_name: fullName,
        email: email || undefined,
        phone_number: phoneNumber || undefined,
        service_address: serviceAddress || undefined,
        sector: sectorId === '' ? null : sectorId,
        device: deviceId === '' ? null : deviceId,
        plan_name: planName || undefined,
        status,
      }
      return isEdit ? updateSubscriber(subscriber.id, body) : createSubscriber(body)
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['subscribers'] })
      onClose()
    },
  })

  function handleClose() {
    mutation.reset()
    onClose()
  }

  return (
    <Dialog open={open} onClose={handleClose} maxWidth="sm" fullWidth>
      <DialogTitle>{isEdit ? `Edit ${subscriber.full_name}` : 'Add Subscriber'}</DialogTitle>
      <DialogContent>
        <Stack spacing={2} sx={{ mt: 1 }}>
          <TextField
            label="Account number"
            value={accountNumber}
            onChange={(e) => setAccountNumber(e.target.value)}
            required
            fullWidth
          />
          <TextField label="Full name" value={fullName} onChange={(e) => setFullName(e.target.value)} required fullWidth />
          <TextField label="Email" value={email} onChange={(e) => setEmail(e.target.value)} fullWidth />
          <TextField label="Phone number" value={phoneNumber} onChange={(e) => setPhoneNumber(e.target.value)} fullWidth />
          <TextField
            label="Service address"
            value={serviceAddress}
            onChange={(e) => setServiceAddress(e.target.value)}
            fullWidth
          />

          <TextField
            select
            label="Sector"
            value={sectorId}
            onChange={(e) => {
              const value = e.target.value === '' ? '' : Number(e.target.value)
              setSectorId(value)
              setDeviceId('')
            }}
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
            label="Device"
            value={deviceId}
            onChange={(e) => setDeviceId(e.target.value === '' ? '' : Number(e.target.value))}
            disabled={devicesQuery.isLoading}
            fullWidth
          >
            <MenuItem value="">Unassigned</MenuItem>
            {devicesInSector.map((d) => (
              <MenuItem key={d.id} value={d.id}>
                {d.name}
              </MenuItem>
            ))}
          </TextField>

          <TextField label="Plan name" value={planName} onChange={(e) => setPlanName(e.target.value)} fullWidth />

          <TextField
            select
            label="Status"
            value={status}
            onChange={(e) => setStatus(e.target.value as SubscriberStatus)}
            fullWidth
          >
            {SUBSCRIBER_STATUSES.map((s) => (
              <MenuItem key={s} value={s}>
                {s.replace(/_/g, ' ')}
              </MenuItem>
            ))}
          </TextField>

          {mutation.isError && <Alert severity="error">{(mutation.error as Error).message}</Alert>}
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={handleClose}>Cancel</Button>
        <Button
          variant="contained"
          onClick={() => mutation.mutate()}
          disabled={mutation.isPending || !accountNumber || !fullName}
        >
          {mutation.isPending ? 'Saving…' : isEdit ? 'Save' : 'Create'}
        </Button>
      </DialogActions>
    </Dialog>
  )
}
