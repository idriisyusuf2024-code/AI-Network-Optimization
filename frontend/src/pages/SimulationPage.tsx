import { useMutation, useQuery } from '@tanstack/react-query'
import { Alert, Box, Button, CircularProgress, MenuItem, Stack, TextField, Typography } from '@mui/material'
import { useState } from 'react'
import { simulate } from '@/api/optimization'
import { fetchSectors } from '@/api/towers'
import { SimulationResultCard } from '@/components/SimulationResultCard'
import type { SimulationType } from './optimizationTypes'

const SIMULATION_TYPES: { value: SimulationType; label: string }[] = [
  { value: 'coverage', label: 'Coverage (baseline only)' },
  { value: 'power_change', label: 'Power Change' },
  { value: 'channel_change', label: 'Channel Change' },
  { value: 'width_change', label: 'Channel Width Change' },
]

export function SimulationPage() {
  const [sectorId, setSectorId] = useState<number | ''>('')
  const [simulationType, setSimulationType] = useState<SimulationType>('coverage')
  const [txPower, setTxPower] = useState('')
  const [centerFrequency, setCenterFrequency] = useState('')
  const [channelWidth, setChannelWidth] = useState('')

  const sectorsQuery = useQuery({ queryKey: ['towers', 'sectors'], queryFn: fetchSectors })

  const mutation = useMutation({
    mutationFn: () => {
      if (sectorId === '') throw new Error('Select a sector first.')
      return simulate({
        sector: sectorId,
        simulation_type: simulationType,
        ...(simulationType === 'power_change' && txPower ? { tx_power_dbm: Number(txPower) } : {}),
        ...(simulationType === 'channel_change' && centerFrequency
          ? { center_frequency_mhz: Number(centerFrequency) }
          : {}),
        ...(simulationType === 'width_change' && channelWidth ? { channel_width_mhz: Number(channelWidth) } : {}),
      })
    },
  })

  return (
    <Box>
      <Typography variant="h5" sx={{ mb: 3 }}>
        RF Twin Simulation
      </Typography>

      <Stack spacing={2} sx={{ maxWidth: 480, mb: 3 }}>
        <TextField
          select
          label="Sector"
          value={sectorId}
          onChange={(e) => setSectorId(e.target.value === '' ? '' : Number(e.target.value))}
          disabled={sectorsQuery.isLoading}
        >
          {sectorsQuery.data?.results.map((sector) => (
            <MenuItem key={sector.id} value={sector.id}>
              {sector.tower_site_name} / {sector.name}
            </MenuItem>
          ))}
        </TextField>

        <TextField
          select
          label="Simulation type"
          value={simulationType}
          onChange={(e) => setSimulationType(e.target.value as SimulationType)}
        >
          {SIMULATION_TYPES.map((t) => (
            <MenuItem key={t.value} value={t.value}>
              {t.label}
            </MenuItem>
          ))}
        </TextField>

        {simulationType === 'power_change' && (
          <TextField
            label="New TX power (dBm)"
            type="number"
            value={txPower}
            onChange={(e) => setTxPower(e.target.value)}
          />
        )}
        {simulationType === 'channel_change' && (
          <TextField
            label="New center frequency (MHz)"
            type="number"
            value={centerFrequency}
            onChange={(e) => setCenterFrequency(e.target.value)}
          />
        )}
        {simulationType === 'width_change' && (
          <TextField
            label="New channel width (MHz)"
            type="number"
            value={channelWidth}
            onChange={(e) => setChannelWidth(e.target.value)}
          />
        )}

        <Button variant="contained" onClick={() => mutation.mutate()} disabled={sectorId === '' || mutation.isPending}>
          {mutation.isPending ? 'Simulating…' : 'Run Simulation'}
        </Button>

        {mutation.isError && <Alert severity="error">{(mutation.error as Error).message}</Alert>}
      </Stack>

      {mutation.isPending && <CircularProgress />}
      {mutation.isSuccess && <SimulationResultCard simulation={mutation.data} />}
    </Box>
  )
}
