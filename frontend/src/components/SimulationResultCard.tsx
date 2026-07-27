import {
  Card,
  CardContent,
  Chip,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableRow,
  Typography,
} from '@mui/material'
import type { RFSimulation, SimulatedResults } from '@/pages/optimizationTypes'

interface SimulationResultCardProps {
  simulation: RFSimulation
}

/**
 * Shared between `RecommendationsPage`'s detail dialog and
 * `SimulationPage` — both render the same baseline-vs-candidate
 * `RFSimulation.simulated_results` shape.
 */
export function SimulationResultCard({ simulation }: SimulationResultCardProps) {
  const results = simulation.simulated_results as unknown as SimulatedResults

  return (
    <Card variant="outlined">
      <CardContent>
        <Stack direction="row" spacing={1} sx={{ mb: 2, alignItems: 'center' }}>
          <Typography variant="subtitle1">Simulation Results</Typography>
          <Chip label={`${(simulation.confidence_score * 100).toFixed(0)}% confidence`} size="small" />
        </Stack>
        <Table size="small">
          <TableHead>
            <TableRow>
              <TableCell />
              <TableCell align="right">Baseline</TableCell>
              <TableCell align="right">Candidate</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            <TableRow>
              <TableCell>Coverage radius</TableCell>
              <TableCell align="right">{results.baseline_coverage_radius_km.toFixed(2)} km</TableCell>
              <TableCell align="right">{results.candidate_coverage_radius_km.toFixed(2)} km</TableCell>
            </TableRow>
            <TableRow>
              <TableCell>Estimated throughput</TableCell>
              <TableCell align="right">{results.baseline_throughput_mbps_estimate.toFixed(1)} Mbps</TableCell>
              <TableCell align="right">{results.candidate_throughput_mbps_estimate.toFixed(1)} Mbps</TableCell>
            </TableRow>
            <TableRow>
              <TableCell>Channel overlap</TableCell>
              <TableCell align="right">{(results.baselinechannel_overlap_ratio * 100).toFixed(0)}%</TableCell>
              <TableCell align="right">{(results.candidatechannel_overlap_ratio * 100).toFixed(0)}%</TableCell>
            </TableRow>
          </TableBody>
        </Table>

        <Stack direction="row" spacing={2} sx={{ mt: 2, flexWrap: 'wrap', gap: 2 }}>
          <Typography variant="body2">
            Subscribers gained: <strong>{results.subscribers_gained_count}</strong>
          </Typography>
          <Typography variant="body2">
            Subscribers lost: <strong>{results.subscribers_lost_count}</strong>
          </Typography>
          <Typography variant="body2">
            Interference reduction: <strong>{results.estimated_interference_reduction_percent}%</strong>
          </Typography>
          <Typography variant="body2">
            Throughput improvement: <strong>{results.estimated_throughput_improvement_percent}%</strong>
          </Typography>
        </Stack>
      </CardContent>
    </Card>
  )
}
