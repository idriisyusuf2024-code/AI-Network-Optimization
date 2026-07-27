import { useMutation } from '@tanstack/react-query'
import {
  Alert,
  Box,
  Button,
  CircularProgress,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Divider,
  Stack,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Typography,
} from '@mui/material'
import { downloadReportCsv } from '@/api/reports'
import {
  REPORT_TYPE_LABELS,
  type CapacityPlanningRow,
  type CapacityPlanningSummary,
  type CustomerExperienceRow,
  type CustomerExperienceSummary,
  type NetworkHealthRow,
  type NetworkHealthSummary,
  type OptimizationActivityRow,
  type OptimizationActivitySummary,
  type Report,
} from '@/pages/reportTypes'

interface ReportDetailDialogProps {
  report: Report | null
  onClose: () => void
}

function SummaryGrid({ entries }: { entries: [string, string | number][] }) {
  return (
    <Stack direction="row" spacing={3} sx={{ mb: 2, flexWrap: 'wrap' }}>
      {entries.map(([label, value]) => (
        <Box key={label}>
          <Typography variant="caption" color="text.secondary">
            {label}
          </Typography>
          <Typography variant="body2">{value}</Typography>
        </Box>
      ))}
    </Stack>
  )
}

function RecordBreakdown({ title, record }: { title: string; record: Record<string, number> }) {
  const entries = Object.entries(record)
  return (
    <Box sx={{ mb: 2 }}>
      <Typography variant="caption" color="text.secondary">
        {title}
      </Typography>
      {entries.length === 0 ? (
        <Typography variant="body2" color="text.secondary">
          None
        </Typography>
      ) : (
        <Stack direction="row" spacing={2} sx={{ flexWrap: 'wrap' }}>
          {entries.map(([key, value]) => (
            <Typography variant="body2" key={key}>
              {key.replace(/_/g, ' ')}: {value}
            </Typography>
          ))}
        </Stack>
      )}
    </Box>
  )
}

function NetworkHealthContent({ rows, summary }: { rows: NetworkHealthRow[]; summary: NetworkHealthSummary }) {
  return (
    <>
      <SummaryGrid
        entries={[
          ['Devices', summary.device_count],
          ['Average Score (Overall)', summary.average_score_overall ?? '—'],
        ]}
      />
      <RecordBreakdown title="RF Events by Type" record={summary.rf_events_by_type} />
      <RecordBreakdown title="RF Events by Severity" record={summary.rf_events_by_severity} />
      <TableContainer>
        <Table size="small">
          <TableHead>
            <TableRow>
              <TableCell>Device</TableCell>
              <TableCell>Average Score</TableCell>
              <TableCell>Samples</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {rows.map((row) => (
              <TableRow key={row.device_id}>
                <TableCell>{row.device__name}</TableCell>
                <TableCell>{row.average_score ?? '—'}</TableCell>
                <TableCell>{row.sample_count}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>
    </>
  )
}

function CapacityPlanningContent({ rows, summary }: { rows: CapacityPlanningRow[]; summary: CapacityPlanningSummary }) {
  return (
    <>
      <SummaryGrid
        entries={[
          ['Sectors', summary.sector_count],
          ['Average Confidence', summary.average_confidence ?? '—'],
        ]}
      />
      <TableContainer>
        <Table size="small">
          <TableHead>
            <TableRow>
              <TableCell>Sector</TableCell>
              <TableCell>Prediction Type</TableCell>
              <TableCell>Predicted Value</TableCell>
              <TableCell>Confidence</TableCell>
              <TableCell>Horizon</TableCell>
              <TableCell>Computed At</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {rows.map((row, i) => (
              <TableRow key={`${row.sector_id}-${i}`}>
                <TableCell>{row.sector_name}</TableCell>
                <TableCell>{row.prediction_type}</TableCell>
                <TableCell>{row.predicted_value}</TableCell>
                <TableCell>{row.confidence_score}</TableCell>
                <TableCell>{row.horizon}</TableCell>
                <TableCell>{new Date(row.computed_at).toLocaleString()}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>
    </>
  )
}

function OptimizationActivityContent({
  rows,
  summary,
}: {
  rows: OptimizationActivityRow[]
  summary: OptimizationActivitySummary
}) {
  return (
    <>
      <SummaryGrid entries={[['Approval Rate', summary.approval_rate !== null ? `${(summary.approval_rate * 100).toFixed(1)}%` : '—']]} />
      <RecordBreakdown title="Recommendations by Status" record={summary.recommendations_by_status} />
      <RecordBreakdown title="Recommendations by Type" record={summary.recommendations_by_type} />
      <RecordBreakdown title="Automation Jobs by Status" record={summary.automation_jobs_by_status} />
      <TableContainer>
        <Table size="small">
          <TableHead>
            <TableRow>
              <TableCell>Sector</TableCell>
              <TableCell>Type</TableCell>
              <TableCell>Status</TableCell>
              <TableCell>Risk</TableCell>
              <TableCell>Confidence</TableCell>
              <TableCell>Created At</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {rows.map((row) => (
              <TableRow key={row.id}>
                <TableCell>{row.sector_id}</TableCell>
                <TableCell>{row.recommendation_type.replace(/_/g, ' ')}</TableCell>
                <TableCell>{row.status.replace(/_/g, ' ')}</TableCell>
                <TableCell>{row.risk_level}</TableCell>
                <TableCell>{row.confidence_score}</TableCell>
                <TableCell>{new Date(row.created_at).toLocaleString()}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>
    </>
  )
}

function CustomerExperienceContent({
  rows,
  summary,
}: {
  rows: CustomerExperienceRow[]
  summary: CustomerExperienceSummary
}) {
  return (
    <>
      <SummaryGrid
        entries={[
          ['Subscribers', summary.subscriber_count],
          ['Average Score', summary.average_score ?? '—'],
          ['Poor Experience Count', summary.poor_experience_count],
        ]}
      />
      <TableContainer>
        <Table size="small">
          <TableHead>
            <TableRow>
              <TableCell>Subscriber</TableCell>
              <TableCell>Account Number</TableCell>
              <TableCell>Score</TableCell>
              <TableCell>Label</TableCell>
              <TableCell>Computed At</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {rows.map((row, i) => (
              <TableRow key={`${row.subscriber_id ?? 'unknown'}-${i}`}>
                <TableCell>{row.subscriber_id ?? '—'}</TableCell>
                <TableCell>{row.subscriber_account_number ?? '—'}</TableCell>
                <TableCell>{row.score}</TableCell>
                <TableCell>{row.label ?? '—'}</TableCell>
                <TableCell>{new Date(row.computed_at).toLocaleString()}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>
    </>
  )
}

function ReportBody({ report }: { report: Report }) {
  switch (report.report_type) {
    case 'network_health': {
      const data = report.data as { rows: NetworkHealthRow[]; summary: NetworkHealthSummary }
      return <NetworkHealthContent rows={data.rows} summary={data.summary} />
    }
    case 'capacity_planning': {
      const data = report.data as { rows: CapacityPlanningRow[]; summary: CapacityPlanningSummary }
      return <CapacityPlanningContent rows={data.rows} summary={data.summary} />
    }
    case 'optimization_activity': {
      const data = report.data as { rows: OptimizationActivityRow[]; summary: OptimizationActivitySummary }
      return <OptimizationActivityContent rows={data.rows} summary={data.summary} />
    }
    case 'customer_experience': {
      const data = report.data as { rows: CustomerExperienceRow[]; summary: CustomerExperienceSummary }
      return <CustomerExperienceContent rows={data.rows} summary={data.summary} />
    }
  }
}

export function ReportDetailDialog({ report, onClose }: ReportDetailDialogProps) {
  const downloadMutation = useMutation({
    mutationFn: async (id: number) => {
      const blob = await downloadReportCsv(id)
      const url = URL.createObjectURL(blob)
      const link = document.createElement('a')
      link.href = url
      link.download = `report-${id}.csv`
      document.body.appendChild(link)
      link.click()
      link.remove()
      URL.revokeObjectURL(url)
    },
  })

  return (
    <Dialog open={Boolean(report)} onClose={onClose} maxWidth="md" fullWidth>
      <DialogTitle>{report && `${REPORT_TYPE_LABELS[report.report_type]} Report #${report.id}`}</DialogTitle>
      <DialogContent>
        {report && report.status === 'pending' && (
          <Stack direction="row" spacing={2} sx={{ py: 2, alignItems: 'center' }}>
            <CircularProgress size={20} />
            <Typography variant="body2" color="text.secondary">
              Still generating…
            </Typography>
          </Stack>
        )}
        {report && report.status === 'failed' && <Alert severity="error">{report.error || 'Report generation failed.'}</Alert>}
        {report && report.status === 'completed' && (
          <>
            {report.narrative && (
              <Typography variant="body1" sx={{ mb: 2, fontStyle: 'italic' }}>
                {report.narrative}
              </Typography>
            )}
            <Divider sx={{ mb: 2 }} />
            <ReportBody report={report} />
          </>
        )}
        {downloadMutation.isError && (
          <Alert severity="error" sx={{ mt: 2 }}>
            {(downloadMutation.error as Error).message}
          </Alert>
        )}
      </DialogContent>
      <DialogActions>
        <Button
          onClick={() => report && downloadMutation.mutate(report.id)}
          disabled={!report || report.status !== 'completed' || downloadMutation.isPending}
        >
          {downloadMutation.isPending ? 'Downloading…' : 'Download CSV'}
        </Button>
        <Button onClick={onClose}>Close</Button>
      </DialogActions>
    </Dialog>
  )
}
