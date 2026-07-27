import { useMutation, useQueryClient } from '@tanstack/react-query'
import {
  Alert,
  Button,
  Checkbox,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  FormControlLabel,
  MenuItem,
  Stack,
  TextField,
} from '@mui/material'
import { useState } from 'react'
import { createJob } from '@/api/automation'
import type { ExecutionMode } from '@/pages/automationTypes'

interface CreateJobDialogProps {
  open: boolean
  recommendationId: number
  onClose: () => void
}

const EXECUTION_MODES: { value: ExecutionMode; label: string }[] = [
  { value: 'manual', label: 'Manual (approve, then execute yourself)' },
  { value: 'scheduled', label: 'Scheduled (execute automatically at a set time)' },
  { value: 'automatic', label: 'Automatic (no human approval — gated by server-side confidence/risk policy)' },
]

export function CreateJobDialog({ open, recommendationId, onClose }: CreateJobDialogProps) {
  const [executionMode, setExecutionMode] = useState<ExecutionMode>('manual')
  const [dryRun, setDryRun] = useState(true)
  const [scheduledFor, setScheduledFor] = useState('')
  const queryClient = useQueryClient()

  const mutation = useMutation({
    mutationFn: () =>
      createJob({
        recommendation: recommendationId,
        execution_mode: executionMode,
        dry_run: dryRun,
        scheduled_for: executionMode === 'scheduled' && scheduledFor ? new Date(scheduledFor).toISOString() : null,
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['automation', 'jobs'] })
      queryClient.invalidateQueries({ queryKey: ['optimization', 'recommendations'] })
      onClose()
    },
  })

  function handleClose() {
    mutation.reset()
    onClose()
  }

  return (
    <Dialog open={open} onClose={handleClose} maxWidth="sm" fullWidth>
      <DialogTitle>Create Automation Job</DialogTitle>
      <DialogContent>
        <Stack spacing={2} sx={{ mt: 1 }}>
          <TextField
            select
            label="Execution mode"
            value={executionMode}
            onChange={(e) => setExecutionMode(e.target.value as ExecutionMode)}
            fullWidth
          >
            {EXECUTION_MODES.map((mode) => (
              <MenuItem key={mode.value} value={mode.value}>
                {mode.label}
              </MenuItem>
            ))}
          </TextField>

          <FormControlLabel
            control={<Checkbox checked={dryRun} onChange={(e) => setDryRun(e.target.checked)} />}
            label="Dry run (log the planned commands without touching any device)"
          />

          {executionMode === 'scheduled' && (
            <TextField
              label="Scheduled for"
              type="datetime-local"
              value={scheduledFor}
              onChange={(e) => setScheduledFor(e.target.value)}
              slotProps={{ inputLabel: { shrink: true } }}
              fullWidth
            />
          )}

          {mutation.isError && <Alert severity="error">{(mutation.error as Error).message}</Alert>}
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={handleClose}>Cancel</Button>
        <Button variant="contained" onClick={() => mutation.mutate()} disabled={mutation.isPending}>
          {mutation.isPending ? 'Creating…' : 'Create Job'}
        </Button>
      </DialogActions>
    </Dialog>
  )
}
