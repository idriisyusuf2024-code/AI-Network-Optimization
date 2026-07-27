import { useQuery } from '@tanstack/react-query'
import {
  Alert,
  Box,
  Card,
  CardContent,
  CircularProgress,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Typography,
  Paper,
} from '@mui/material'
import { fetchExecutiveSummary } from '@/api/dashboard'

function KpiCard({ title, value, hint }: { title: string; value: string; hint?: string }) {
  return (
    <Card sx={{ minWidth: 220, flex: 1 }}>
      <CardContent>
        <Typography variant="overline" color="text.secondary">
          {title}
        </Typography>
        <Typography variant="h4">{value}</Typography>
        {hint && (
          <Typography variant="body2" color="text.secondary">
            {hint}
          </Typography>
        )}
      </CardContent>
    </Card>
  )
}

function formatScore(value: number | null): { text: string; hint?: string } {
  if (value === null) return { text: '—', hint: 'Insufficient recent data' }
  return { text: value.toFixed(1) }
}

function formatRate(value: number | null): { text: string; hint?: string } {
  if (value === null) return { text: '—', hint: 'No decided recommendations in the last 30 days' }
  return { text: `${(value * 100).toFixed(1)}%` }
}

export function ExecutiveSummaryPage() {
  const { data, isLoading, isError, error } = useQuery({
    queryKey: ['dashboard', 'executive-summary'],
    queryFn: fetchExecutiveSummary,
  })

  if (isLoading) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', mt: 8 }}>
        <CircularProgress />
      </Box>
    )
  }

  if (isError || !data) {
    return (
      <Alert severity="error">
        Failed to load executive summary: {(error as Error)?.message}
      </Alert>
    )
  }

  const healthScore = formatScore(data.average_health_score)
  const experienceScore = formatScore(data.average_customer_experience_score)
  const approvalRate = formatRate(data.recommendation_approval_rate_30d)

  return (
    <Box>
      <Typography variant="h5" sx={{ mb: 3 }}>
        Executive Summary
      </Typography>

      <Stack direction="row" spacing={2} sx={{ mb: 3, flexWrap: 'wrap', gap: 2 }}>
        <KpiCard title="Total Subscribers" value={String(data.total_subscribers)} />
        <KpiCard title="Average Health Score" value={healthScore.text} hint={healthScore.hint} />
        <KpiCard title="Average Customer Experience" value={experienceScore.text} hint={experienceScore.hint} />
        <KpiCard title="Recommendation Approval Rate (30d)" value={approvalRate.text} hint={approvalRate.hint} />
      </Stack>

      <Typography variant="h6" sx={{ mb: 1 }}>
        Top Risk Sectors
      </Typography>
      <TableContainer component={Paper}>
        <Table size="small">
          <TableHead>
            <TableRow>
              <TableCell>Rank</TableCell>
              <TableCell>Sector</TableCell>
              <TableCell align="right">Open RF Events</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {data.top_risk_sectors.length === 0 && (
              <TableRow>
                <TableCell colSpan={3}>
                  <Typography variant="body2" color="text.secondary">
                    No sectors currently have unresolved RF events.
                  </Typography>
                </TableCell>
              </TableRow>
            )}
            {data.top_risk_sectors.map((sector, index) => (
              <TableRow key={sector.sector_id}>
                <TableCell>{index + 1}</TableCell>
                <TableCell>{sector.sector__name}</TableCell>
                <TableCell align="right">{sector.open_event_count}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>
    </Box>
  )
}
