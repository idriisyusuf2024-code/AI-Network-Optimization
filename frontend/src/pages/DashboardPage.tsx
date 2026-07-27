import { useQuery } from '@tanstack/react-query'
import { Alert, Box, Card, CardContent, Chip, CircularProgress, Stack, Typography } from '@mui/material'
import { fetchNetworkOverview } from '@/api/dashboard'
import { SEVERITY_COLOR } from './dashboardTypes'

function StatusBreakdownCard({ title, counts }: { title: string; counts: Record<string, number> }) {
  const total = Object.values(counts).reduce((sum, n) => sum + n, 0)
  return (
    <Card sx={{ minWidth: 220, flex: 1 }}>
      <CardContent>
        <Typography variant="overline" color="text.secondary">
          {title}
        </Typography>
        <Typography variant="h4">{total}</Typography>
        <Stack direction="row" spacing={1} sx={{ mt: 1, flexWrap: 'wrap' }}>
          {Object.entries(counts).map(([status, count]) => (
            <Chip key={status} label={`${status}: ${count}`} size="small" />
          ))}
          {total === 0 && (
            <Typography variant="body2" color="text.secondary">
              None recorded
            </Typography>
          )}
        </Stack>
      </CardContent>
    </Card>
  )
}

function CountCard({ title, value, color }: { title: string; value: number; color?: 'error' | 'warning' }) {
  return (
    <Card sx={{ minWidth: 200, flex: 1 }}>
      <CardContent>
        <Typography variant="overline" color="text.secondary">
          {title}
        </Typography>
        <Typography variant="h4" color={color ? `${color}.main` : undefined}>
          {value}
        </Typography>
      </CardContent>
    </Card>
  )
}

export function DashboardPage() {
  const { data, isLoading, isError, error } = useQuery({
    queryKey: ['dashboard', 'network-overview'],
    queryFn: fetchNetworkOverview,
  })

  if (isLoading) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', mt: 8 }}>
        <CircularProgress />
      </Box>
    )
  }

  if (isError || !data) {
    return <Alert severity="error">Failed to load network overview: {(error as Error)?.message}</Alert>
  }

  return (
    <Box>
      <Typography variant="h5" sx={{ mb: 3 }}>
        Network Overview
      </Typography>

      <Stack direction="row" spacing={2} sx={{ mb: 2, flexWrap: 'wrap', gap: 2 }}>
        <StatusBreakdownCard title="Tower Sites" counts={data.towers_by_status} />
        <StatusBreakdownCard title="Sectors" counts={data.sectors_by_status} />
        <StatusBreakdownCard title="Devices" counts={data.devices_by_status} />
        <StatusBreakdownCard title="Subscribers" counts={data.subscribers_by_status} />
      </Stack>

      <Stack direction="row" spacing={2} sx={{ mb: 2, flexWrap: 'wrap', gap: 2 }}>
        <Card sx={{ minWidth: 220, flex: 1 }}>
          <CardContent>
            <Typography variant="overline" color="text.secondary">
              Average Health Score (24h)
            </Typography>
            <Typography variant="h4">
              {data.average_health_score === null ? '—' : data.average_health_score.toFixed(1)}
            </Typography>
            {data.average_health_score === null && (
              <Typography variant="body2" color="text.secondary">
                Insufficient recent data
              </Typography>
            )}
          </CardContent>
        </Card>

        <Card sx={{ minWidth: 260, flex: 1 }}>
          <CardContent>
            <Typography variant="overline" color="text.secondary">
              Unresolved RF Events
            </Typography>
            <Stack direction="row" spacing={1} sx={{ mt: 1, flexWrap: 'wrap' }}>
              {Object.entries(data.unresolved_rf_events_by_severity).map(([severity, count]) => (
                <Chip
                  key={severity}
                  label={`${severity}: ${count}`}
                  color={SEVERITY_COLOR[severity] ?? 'default'}
                  size="small"
                />
              ))}
              {Object.keys(data.unresolved_rf_events_by_severity).length === 0 && (
                <Typography variant="body2" color="text.secondary">
                  None unresolved
                </Typography>
              )}
            </Stack>
          </CardContent>
        </Card>
      </Stack>

      <Stack direction="row" spacing={2} sx={{ flexWrap: 'wrap', gap: 2 }}>
        <CountCard title="Pending Recommendations" value={data.pending_recommendations_count} />
        <CountCard title="Pending Automation Jobs" value={data.pending_automation_jobs_count} />
        <CountCard
          title="Failed Automation Jobs"
          value={data.failed_automation_jobs_count}
          color={data.failed_automation_jobs_count > 0 ? 'error' : undefined}
        />
      </Stack>
    </Box>
  )
}
