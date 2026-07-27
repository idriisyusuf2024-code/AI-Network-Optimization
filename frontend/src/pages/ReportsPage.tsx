import { useQuery } from '@tanstack/react-query'
import {
  Alert,
  Box,
  Button,
  Chip,
  CircularProgress,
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
import { fetchReports, type ReportFilters } from '@/api/reports'
import { CAN_GENERATE_REPORTS, hasRole } from '@/auth/permissions'
import { useAuthStore } from '@/auth/store'
import { GenerateReportDialog } from '@/components/GenerateReportDialog'
import { ReportDetailDialog } from '@/components/ReportDetailDialog'
import { REPORT_TYPE_LABELS, type Report, type ReportType } from './reportTypes'

const REPORT_TYPE_OPTIONS = Object.keys(REPORT_TYPE_LABELS) as ReportType[]
const STATUS_OPTIONS = ['pending', 'completed', 'failed'] as const

const STATUS_COLOR: Record<string, 'success' | 'warning' | 'error'> = {
  completed: 'success',
  pending: 'warning',
  failed: 'error',
}

export function ReportsPage() {
  const user = useAuthStore((s) => s.user)
  const [filters, setFilters] = useState<ReportFilters>({})
  const [generateOpen, setGenerateOpen] = useState(false)
  const [selectedReport, setSelectedReport] = useState<Report | null>(null)
  const canGenerate = hasRole(user?.role, CAN_GENERATE_REPORTS)

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ['reports', filters],
    queryFn: () => fetchReports(filters),
    // Bounded polling: only keep checking back while something in the
    // current page is still generating — most of the time there's
    // nothing in flight, unlike NocAlertsPage's unconditional 30s poll.
    refetchInterval: (query) => (query.state.data?.results.some((r) => r.status === 'pending') ? 5000 : false),
  })

  if (isLoading) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', mt: 8 }}>
        <CircularProgress />
      </Box>
    )
  }

  if (isError || !data) {
    return <Alert severity="error">Failed to load reports: {(error as Error)?.message}</Alert>
  }

  return (
    <Box>
      <Stack direction="row" sx={{ mb: 2, justifyContent: 'space-between', alignItems: 'center' }}>
        <Typography variant="h5">Reports</Typography>
        {canGenerate && (
          <Button variant="contained" onClick={() => setGenerateOpen(true)}>
            Generate Report
          </Button>
        )}
      </Stack>

      <Stack direction="row" spacing={2} sx={{ mb: 2 }}>
        <TextField
          select
          size="small"
          label="Type"
          value={filters.report_type ?? ''}
          onChange={(e) => setFilters((f) => ({ ...f, report_type: (e.target.value || undefined) as never }))}
          sx={{ minWidth: 200 }}
        >
          <MenuItem value="">All</MenuItem>
          {REPORT_TYPE_OPTIONS.map((t) => (
            <MenuItem key={t} value={t}>
              {REPORT_TYPE_LABELS[t]}
            </MenuItem>
          ))}
        </TextField>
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
      </Stack>

      <TableContainer component={Paper}>
        <Table size="small">
          <TableHead>
            <TableRow>
              <TableCell>Type</TableCell>
              <TableCell>Status</TableCell>
              <TableCell>Period Start</TableCell>
              <TableCell>Period End</TableCell>
              <TableCell>Requested By</TableCell>
              <TableCell>Created At</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {data.results.length === 0 && (
              <TableRow>
                <TableCell colSpan={6}>
                  <Typography variant="body2" color="text.secondary">
                    No reports match these filters.
                  </Typography>
                </TableCell>
              </TableRow>
            )}
            {data.results.map((report) => (
              <TableRow key={report.id} hover onClick={() => setSelectedReport(report)} sx={{ cursor: 'pointer' }}>
                <TableCell>{REPORT_TYPE_LABELS[report.report_type]}</TableCell>
                <TableCell>
                  <Chip label={report.status} color={STATUS_COLOR[report.status] ?? 'default'} size="small" />
                </TableCell>
                <TableCell>{new Date(report.period_start).toLocaleString()}</TableCell>
                <TableCell>{new Date(report.period_end).toLocaleString()}</TableCell>
                <TableCell>{report.requested_by_username ?? '—'}</TableCell>
                <TableCell>{new Date(report.created_at).toLocaleString()}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>

      <GenerateReportDialog open={generateOpen} onClose={() => setGenerateOpen(false)} />
      <ReportDetailDialog report={selectedReport} onClose={() => setSelectedReport(null)} />
    </Box>
  )
}
