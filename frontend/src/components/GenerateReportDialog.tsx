import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Alert, Button, Dialog, DialogActions, DialogContent, DialogTitle, MenuItem, Stack, TextField } from '@mui/material'
import { useState } from 'react'
import { generateReport } from '@/api/reports'
import { REPORT_TYPE_LABELS, type ReportType } from '@/pages/reportTypes'

interface GenerateReportDialogProps {
  open: boolean
  onClose: () => void
}

const REPORT_TYPE_OPTIONS = Object.keys(REPORT_TYPE_LABELS) as ReportType[]

export function GenerateReportDialog({ open, onClose }: GenerateReportDialogProps) {
  const [reportType, setReportType] = useState<ReportType>('network_health')
  const [periodStart, setPeriodStart] = useState('')
  const [periodEnd, setPeriodEnd] = useState('')
  const queryClient = useQueryClient()

  const mutation = useMutation({
    mutationFn: () =>
      generateReport({
        report_type: reportType,
        period_start: new Date(periodStart).toISOString(),
        period_end: new Date(periodEnd).toISOString(),
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['reports'] })
      handleClose()
    },
  })

  function handleClose() {
    mutation.reset()
    setPeriodStart('')
    setPeriodEnd('')
    onClose()
  }

  return (
    <Dialog open={open} onClose={handleClose} maxWidth="sm" fullWidth>
      <DialogTitle>Generate Report</DialogTitle>
      <DialogContent>
        <Stack spacing={2} sx={{ mt: 1 }}>
          <TextField
            select
            label="Report type"
            value={reportType}
            onChange={(e) => setReportType(e.target.value as ReportType)}
            fullWidth
          >
            {REPORT_TYPE_OPTIONS.map((t) => (
              <MenuItem key={t} value={t}>
                {REPORT_TYPE_LABELS[t]}
              </MenuItem>
            ))}
          </TextField>

          <TextField
            label="Period start"
            type="datetime-local"
            value={periodStart}
            onChange={(e) => setPeriodStart(e.target.value)}
            slotProps={{ inputLabel: { shrink: true } }}
            fullWidth
          />

          <TextField
            label="Period end"
            type="datetime-local"
            value={periodEnd}
            onChange={(e) => setPeriodEnd(e.target.value)}
            slotProps={{ inputLabel: { shrink: true } }}
            fullWidth
          />

          {mutation.isError && <Alert severity="error">{(mutation.error as Error).message}</Alert>}
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={handleClose}>Cancel</Button>
        <Button
          variant="contained"
          onClick={() => mutation.mutate()}
          disabled={mutation.isPending || !periodStart || !periodEnd}
        >
          {mutation.isPending ? 'Generating…' : 'Generate'}
        </Button>
      </DialogActions>
    </Dialog>
  )
}
