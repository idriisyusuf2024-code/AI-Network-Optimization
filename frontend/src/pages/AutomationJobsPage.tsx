import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  Alert,
  Box,
  Button,
  Chip,
  CircularProgress,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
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
import { approveJob, executeJob, fetchJobs, rollbackJob, type JobFilters } from '@/api/automation'
import { hasRole, RF_ENGINEER_OR_ABOVE } from '@/auth/permissions'
import { useAuthStore } from '@/auth/store'
import type { AutomationJob } from './automationTypes'

const STATUS_OPTIONS = [
  'pending_approval',
  'approved',
  'scheduled',
  'running',
  'succeeded',
  'failed',
  'rolled_back',
  'cancelled',
] as const

const STATUS_COLOR: Record<string, 'success' | 'warning' | 'error' | 'default'> = {
  succeeded: 'success',
  approved: 'success',
  failed: 'error',
  rolled_back: 'warning',
  cancelled: 'default',
  pending_approval: 'default',
  scheduled: 'default',
  running: 'warning',
}

export function AutomationJobsPage() {
  const user = useAuthStore((s) => s.user)
  const [filters, setFilters] = useState<JobFilters>({})
  const [resultJob, setResultJob] = useState<AutomationJob | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const canAct = hasRole(user?.role, RF_ENGINEER_OR_ABOVE)
  const queryClient = useQueryClient()

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ['automation', 'jobs', filters],
    queryFn: () => fetchJobs(filters),
  })

  function invalidate() {
    queryClient.invalidateQueries({ queryKey: ['automation', 'jobs'] })
    queryClient.invalidateQueries({ queryKey: ['optimization', 'recommendations'] })
  }

  const approveMutation = useMutation({
    mutationFn: approveJob,
    onSuccess: invalidate,
    onError: (err: Error) => setActionError(err.message),
  })
  const executeMutation = useMutation({
    mutationFn: executeJob,
    onSuccess: invalidate,
    onError: (err: Error) => setActionError(err.message),
  })
  const rollbackMutation = useMutation({
    mutationFn: (id: number) => rollbackJob(id),
    onSuccess: invalidate,
    onError: (err: Error) => setActionError(err.message),
  })

  if (isLoading) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', mt: 8 }}>
        <CircularProgress />
      </Box>
    )
  }

  if (isError || !data) {
    return <Alert severity="error">Failed to load automation jobs: {(error as Error)?.message}</Alert>
  }

  return (
    <Box>
      <Typography variant="h5" sx={{ mb: 2 }}>
        Automation Jobs
      </Typography>

      <TextField
        select
        size="small"
        label="Status"
        value={filters.status ?? ''}
        onChange={(e) => setFilters((f) => ({ ...f, status: (e.target.value || undefined) as never }))}
        sx={{ minWidth: 180, mb: 2 }}
      >
        <MenuItem value="">All</MenuItem>
        {STATUS_OPTIONS.map((s) => (
          <MenuItem key={s} value={s}>
            {s.replace(/_/g, ' ')}
          </MenuItem>
        ))}
      </TextField>

      {actionError && (
        <Alert severity="error" sx={{ mb: 2 }} onClose={() => setActionError(null)}>
          {actionError}
        </Alert>
      )}

      <TableContainer component={Paper}>
        <Table size="small">
          <TableHead>
            <TableRow>
              <TableCell>Sector</TableCell>
              <TableCell>Type</TableCell>
              <TableCell>Execution Mode</TableCell>
              <TableCell>Status</TableCell>
              <TableCell>Dry Run</TableCell>
              <TableCell>Created At</TableCell>
              <TableCell>Actions</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {data.results.length === 0 && (
              <TableRow>
                <TableCell colSpan={7}>
                  <Typography variant="body2" color="text.secondary">
                    No automation jobs match these filters.
                  </Typography>
                </TableCell>
              </TableRow>
            )}
            {data.results.map((job) => (
              <TableRow key={job.id}>
                <TableCell>{job.sector_name}</TableCell>
                <TableCell>{job.recommendation_type.replace(/_/g, ' ')}</TableCell>
                <TableCell>{job.execution_mode}</TableCell>
                <TableCell>
                  <Chip label={job.status.replace(/_/g, ' ')} color={STATUS_COLOR[job.status] ?? 'default'} size="small" />
                </TableCell>
                <TableCell>{job.dry_run ? 'Yes' : 'No'}</TableCell>
                <TableCell>{new Date(job.created_at).toLocaleString()}</TableCell>
                <TableCell>
                  <Stack direction="row" spacing={1}>
                    <Button size="small" onClick={() => setResultJob(job)}>
                      Details
                    </Button>
                    {canAct && job.status === 'pending_approval' && (
                      <Button
                        size="small"
                        variant="contained"
                        onClick={() => approveMutation.mutate(job.id)}
                        disabled={approveMutation.isPending}
                      >
                        Approve
                      </Button>
                    )}
                    {canAct && (job.status === 'approved' || job.status === 'scheduled') && (
                      <Button
                        size="small"
                        variant="contained"
                        onClick={() => executeMutation.mutate(job.id)}
                        disabled={executeMutation.isPending}
                      >
                        Execute
                      </Button>
                    )}
                    {canAct && (job.status === 'succeeded' || job.status === 'failed') && job.rollback_of === null && (
                      <Button
                        size="small"
                        color="warning"
                        variant="outlined"
                        onClick={() => rollbackMutation.mutate(job.id)}
                        disabled={rollbackMutation.isPending}
                      >
                        Rollback
                      </Button>
                    )}
                  </Stack>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>

      <Dialog open={Boolean(resultJob)} onClose={() => setResultJob(null)} maxWidth="sm" fullWidth>
        <DialogTitle>Job #{resultJob?.id} Result</DialogTitle>
        <DialogContent>
          <Box component="pre" sx={{ whiteSpace: 'pre-wrap', fontSize: 13 }}>
            {resultJob ? JSON.stringify(resultJob.result, null, 2) : ''}
          </Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setResultJob(null)}>Close</Button>
        </DialogActions>
      </Dialog>
    </Box>
  )
}
