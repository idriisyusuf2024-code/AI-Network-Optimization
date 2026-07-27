import { useQuery } from '@tanstack/react-query'
import {
  Alert,
  Box,
  Chip,
  CircularProgress,
  Paper,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Typography,
} from '@mui/material'
import { fetchNocAlerts } from '@/api/dashboard'
import { SEVERITY_COLOR } from './dashboardTypes'

const POLL_INTERVAL_MS = 30_000

function formatDate(value: string | null): string {
  if (!value) return '—'
  return new Date(value).toLocaleString()
}

function EmptyRow({ colSpan, message }: { colSpan: number; message: string }) {
  return (
    <TableRow>
      <TableCell colSpan={colSpan}>
        <Typography variant="body2" color="text.secondary">
          {message}
        </Typography>
      </TableCell>
    </TableRow>
  )
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <Box sx={{ mb: 4 }}>
      <Typography variant="h6" sx={{ mb: 1 }}>
        {title}
      </Typography>
      <TableContainer component={Paper}>{children}</TableContainer>
    </Box>
  )
}

export function NocAlertsPage() {
  const { data, isLoading, isError, error } = useQuery({
    queryKey: ['dashboard', 'noc-alerts'],
    queryFn: fetchNocAlerts,
    refetchInterval: POLL_INTERVAL_MS,
  })

  if (isLoading) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', mt: 8 }}>
        <CircularProgress />
      </Box>
    )
  }

  if (isError || !data) {
    return <Alert severity="error">Failed to load NOC alerts: {(error as Error)?.message}</Alert>
  }

  return (
    <Box>
      <Typography variant="h5" sx={{ mb: 3 }}>
        NOC Alerts
      </Typography>

      <Section title={`Unresolved RF Events (${data.unresolved_rf_events.length})`}>
        <Table size="small">
          <TableHead>
            <TableRow>
              <TableCell>Type</TableCell>
              <TableCell>Severity</TableCell>
              <TableCell>Device</TableCell>
              <TableCell>Sector</TableCell>
              <TableCell>Detected At</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {data.unresolved_rf_events.length === 0 && (
              <EmptyRow colSpan={5} message="No unresolved RF events." />
            )}
            {data.unresolved_rf_events.map((event) => (
              <TableRow key={event.id}>
                <TableCell>{event.event_type}</TableCell>
                <TableCell>
                  <Chip label={event.severity} color={SEVERITY_COLOR[event.severity] ?? 'default'} size="small" />
                </TableCell>
                <TableCell>{event.device_id ?? '—'}</TableCell>
                <TableCell>{event.sector_id ?? '—'}</TableCell>
                <TableCell>{formatDate(event.detected_at)}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </Section>

      <Section title={`High-Risk Devices (${data.high_risk_devices.length})`}>
        <Table size="small">
          <TableHead>
            <TableRow>
              <TableCell>Device</TableCell>
              <TableCell align="right">Risk Score</TableCell>
              <TableCell>Risk Level</TableCell>
              <TableCell>Computed At</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {data.high_risk_devices.length === 0 && <EmptyRow colSpan={4} message="No high-risk devices." />}
            {data.high_risk_devices.map((device) => (
              <TableRow key={device.device_id}>
                <TableCell>{device.device_id}</TableCell>
                <TableCell align="right">{device.risk_score.toFixed(1)}</TableCell>
                <TableCell>
                  <Chip label={device.risk_level} color={SEVERITY_COLOR[device.risk_level] ?? 'default'} size="small" />
                </TableCell>
                <TableCell>{formatDate(device.computed_at)}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </Section>

      <Section title={`Failed Automation Jobs (${data.failed_automation_jobs.length})`}>
        <Table size="small">
          <TableHead>
            <TableRow>
              <TableCell>Job</TableCell>
              <TableCell>Recommendation</TableCell>
              <TableCell>Executed At</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {data.failed_automation_jobs.length === 0 && (
              <EmptyRow colSpan={3} message="No failed automation jobs." />
            )}
            {data.failed_automation_jobs.map((job) => (
              <TableRow key={job.id}>
                <TableCell>{job.id}</TableCell>
                <TableCell>{job.recommendation_id}</TableCell>
                <TableCell>{formatDate(job.executed_at)}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </Section>

      <Section title={`Pending Recommendations (${data.pending_recommendations.length})`}>
        <Table size="small">
          <TableHead>
            <TableRow>
              <TableCell>Sector</TableCell>
              <TableCell>Type</TableCell>
              <TableCell>Risk Level</TableCell>
              <TableCell>Created At</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {data.pending_recommendations.length === 0 && (
              <EmptyRow colSpan={4} message="No pending recommendations." />
            )}
            {data.pending_recommendations.map((rec) => (
              <TableRow key={rec.id}>
                <TableCell>{rec.sector_id}</TableCell>
                <TableCell>{rec.recommendation_type}</TableCell>
                <TableCell>
                  <Chip label={rec.risk_level} color={SEVERITY_COLOR[rec.risk_level] ?? 'default'} size="small" />
                </TableCell>
                <TableCell>{formatDate(rec.created_at)}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </Section>
    </Box>
  )
}
