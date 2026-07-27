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
  Snackbar,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  TextField,
  Typography,
  Paper,
} from '@mui/material'
import { useState } from 'react'
import {
  approveRecommendation,
  fetchRecommendations,
  generateRecommendations,
  rejectRecommendation,
  type RecommendationFilters,
} from '@/api/optimization'
import { hasRole, NOC_OR_ABOVE, RF_ENGINEER_OR_ABOVE } from '@/auth/permissions'
import { useAuthStore } from '@/auth/store'
import { CreateJobDialog } from '@/components/CreateJobDialog'
import { SimulationResultCard } from '@/components/SimulationResultCard'
import { SEVERITY_COLOR } from './dashboardTypes'
import type { OptimizationRecommendation, RecommendationJsonField } from './optimizationTypes'

const STATUS_OPTIONS = ['pending', 'approved', 'rejected', 'applied', 'rolled_back', 'expired'] as const
const TYPE_OPTIONS = [
  'channel_selection',
  'tx_power',
  'channel_width',
  'client_redistribution',
  'sector_load_balancing',
  'frequency_planning',
] as const
const RISK_OPTIONS = ['low', 'medium', 'high', 'critical'] as const

function JsonFieldList({ data }: { data: RecommendationJsonField }) {
  const entries = Object.entries(data)
  if (entries.length === 0) {
    return (
      <Typography variant="body2" color="text.secondary">
        —
      </Typography>
    )
  }
  return (
    <Stack spacing={0.5}>
      {entries.map(([key, value]) => (
        <Typography key={key} variant="body2">
          <strong>{key}:</strong> {typeof value === 'object' ? JSON.stringify(value) : String(value)}
        </Typography>
      ))}
    </Stack>
  )
}

function RecommendationDetailDialog({
  recommendation,
  onClose,
}: {
  recommendation: OptimizationRecommendation
  onClose: () => void
}) {
  const user = useAuthStore((s) => s.user)
  const queryClient = useQueryClient()
  const [createJobOpen, setCreateJobOpen] = useState(false)
  const canReview = hasRole(user?.role, RF_ENGINEER_OR_ABOVE)

  const approveMutation = useMutation({
    mutationFn: () => approveRecommendation(recommendation.id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['optimization', 'recommendations'] })
      onClose()
    },
  })
  const rejectMutation = useMutation({
    mutationFn: () => rejectRecommendation(recommendation.id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['optimization', 'recommendations'] })
      onClose()
    },
  })

  return (
    <>
      <Dialog open onClose={onClose} maxWidth="md" fullWidth>
        <DialogTitle>
          {recommendation.sector_name} — {recommendation.recommendation_type.replace(/_/g, ' ')}
        </DialogTitle>
        <DialogContent>
          <Stack spacing={2}>
            <Stack direction="row" spacing={1}>
              <Chip label={recommendation.status} size="small" />
              <Chip
                label={`risk: ${recommendation.risk_level}`}
                color={SEVERITY_COLOR[recommendation.risk_level] ?? 'default'}
                size="small"
              />
              <Chip label={`${(recommendation.confidence_score * 100).toFixed(0)}% confidence`} size="small" />
            </Stack>

            <SimulationResultCard simulation={recommendation.simulation} />

            <Box>
              <Typography variant="subtitle2">Current values</Typography>
              <JsonFieldList data={recommendation.current_values as RecommendationJsonField} />
            </Box>
            <Box>
              <Typography variant="subtitle2">Recommended values</Typography>
              <JsonFieldList data={recommendation.recommended_values as RecommendationJsonField} />
            </Box>
            <Box>
              <Typography variant="subtitle2">Expected improvement</Typography>
              <JsonFieldList data={recommendation.expected_improvement as RecommendationJsonField} />
            </Box>
            <Box>
              <Typography variant="subtitle2">Risk factors</Typography>
              <JsonFieldList data={recommendation.risk_factors as RecommendationJsonField} />
            </Box>
            <Box>
              <Typography variant="subtitle2">Rollback plan</Typography>
              <JsonFieldList data={recommendation.rollback_plan as RecommendationJsonField} />
            </Box>

            {(approveMutation.isError || rejectMutation.isError) && (
              <Alert severity="error">
                {((approveMutation.error ?? rejectMutation.error) as Error).message}
              </Alert>
            )}
          </Stack>
        </DialogContent>
        <DialogActions>
          {canReview && recommendation.status === 'pending' && (
            <>
              <Button color="error" onClick={() => rejectMutation.mutate()} disabled={rejectMutation.isPending}>
                Reject
              </Button>
              <Button variant="contained" onClick={() => approveMutation.mutate()} disabled={approveMutation.isPending}>
                Approve
              </Button>
            </>
          )}
          {canReview && recommendation.status === 'approved' && (
            <Button variant="contained" onClick={() => setCreateJobOpen(true)}>
              Create Automation Job
            </Button>
          )}
          <Button onClick={onClose}>Close</Button>
        </DialogActions>
      </Dialog>

      <CreateJobDialog
        open={createJobOpen}
        recommendationId={recommendation.id}
        onClose={() => {
          setCreateJobOpen(false)
          onClose()
        }}
      />
    </>
  )
}

export function RecommendationsPage() {
  const user = useAuthStore((s) => s.user)
  const [filters, setFilters] = useState<RecommendationFilters>({})
  const [selected, setSelected] = useState<OptimizationRecommendation | null>(null)
  const [snackbar, setSnackbar] = useState<string | null>(null)
  const canGenerate = hasRole(user?.role, NOC_OR_ABOVE)

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ['optimization', 'recommendations', filters],
    queryFn: () => fetchRecommendations(filters),
  })

  const generateMutation = useMutation({
    mutationFn: generateRecommendations,
    onSuccess: (result) => setSnackbar(`Recommendation generation triggered (task ${result.task_id}).`),
    onError: (err: Error) => setSnackbar(err.message),
  })

  if (isLoading) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', mt: 8 }}>
        <CircularProgress />
      </Box>
    )
  }

  if (isError || !data) {
    return <Alert severity="error">Failed to load recommendations: {(error as Error)?.message}</Alert>
  }

  return (
    <Box>
      <Stack direction="row" sx={{ mb: 2, justifyContent: 'space-between', alignItems: 'center' }}>
        <Typography variant="h5">Recommendations</Typography>
        {canGenerate && (
          <Button
            variant="outlined"
            onClick={() => generateMutation.mutate()}
            disabled={generateMutation.isPending}
          >
            {generateMutation.isPending ? 'Triggering…' : 'Generate Recommendations'}
          </Button>
        )}
      </Stack>

      <Stack direction="row" spacing={2} sx={{ mb: 2 }}>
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
          label="Type"
          value={filters.recommendation_type ?? ''}
          onChange={(e) =>
            setFilters((f) => ({ ...f, recommendation_type: (e.target.value || undefined) as never }))
          }
          sx={{ minWidth: 200 }}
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
          label="Risk"
          value={filters.risk_level ?? ''}
          onChange={(e) => setFilters((f) => ({ ...f, risk_level: (e.target.value || undefined) as never }))}
          sx={{ minWidth: 140 }}
        >
          <MenuItem value="">All</MenuItem>
          {RISK_OPTIONS.map((r) => (
            <MenuItem key={r} value={r}>
              {r}
            </MenuItem>
          ))}
        </TextField>
      </Stack>

      <TableContainer component={Paper}>
        <Table size="small">
          <TableHead>
            <TableRow>
              <TableCell>Sector</TableCell>
              <TableCell>Type</TableCell>
              <TableCell>Risk</TableCell>
              <TableCell align="right">Confidence</TableCell>
              <TableCell>Status</TableCell>
              <TableCell>Created At</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {data.results.length === 0 && (
              <TableRow>
                <TableCell colSpan={6}>
                  <Typography variant="body2" color="text.secondary">
                    No recommendations match these filters.
                  </Typography>
                </TableCell>
              </TableRow>
            )}
            {data.results.map((rec) => (
              <TableRow key={rec.id} hover sx={{ cursor: 'pointer' }} onClick={() => setSelected(rec)}>
                <TableCell>{rec.sector_name}</TableCell>
                <TableCell>{rec.recommendation_type.replace(/_/g, ' ')}</TableCell>
                <TableCell>
                  <Chip label={rec.risk_level} color={SEVERITY_COLOR[rec.risk_level] ?? 'default'} size="small" />
                </TableCell>
                <TableCell align="right">{(rec.confidence_score * 100).toFixed(0)}%</TableCell>
                <TableCell>
                  <Chip label={rec.status} size="small" />
                </TableCell>
                <TableCell>{new Date(rec.created_at).toLocaleString()}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>

      {selected && <RecommendationDetailDialog recommendation={selected} onClose={() => setSelected(null)} />}

      <Snackbar
        open={Boolean(snackbar)}
        autoHideDuration={5000}
        onClose={() => setSnackbar(null)}
        message={snackbar}
      />
    </Box>
  )
}
