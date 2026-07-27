import { useMutation } from '@tanstack/react-query'
import {
  Alert,
  Box,
  Button,
  Chip,
  Paper,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Typography,
} from '@mui/material'
import { analyzeNetwork } from '@/api/insights'
import { SEVERITY_COLOR } from './dashboardTypes'

export function NetworkInsightsPage() {
  const mutation = useMutation({ mutationFn: analyzeNetwork })
  const result = mutation.data

  return (
    <Box>
      <Typography variant="h5" sx={{ mb: 1 }}>
        AI Insights
      </Typography>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 3 }}>
        Ask Gemini to analyze current health scores, RF events, and hardware risk to identify what's wrong with the
        network right now.
      </Typography>

      <Button variant="contained" onClick={() => mutation.mutate()} disabled={mutation.isPending} sx={{ mb: 3 }}>
        {mutation.isPending ? 'Analyzing…' : 'Analyze Network'}
      </Button>

      {mutation.isError && <Alert severity="error">{(mutation.error as Error).message}</Alert>}

      {result && !result.available && <Alert severity="warning">{result.detail}</Alert>}

      {result && result.available && (
        <>
          <Typography variant="body1" sx={{ mb: 3, fontStyle: 'italic' }}>
            {result.summary}
          </Typography>

          {(!result.faulty_devices || result.faulty_devices.length === 0) && (
            <Alert severity="success">No red flags found — network looks healthy.</Alert>
          )}

          {result.faulty_devices && result.faulty_devices.length > 0 && (
            <TableContainer component={Paper}>
              <Table size="small">
                <TableHead>
                  <TableRow>
                    <TableCell>Device</TableCell>
                    <TableCell>Issue</TableCell>
                    <TableCell>Root Cause</TableCell>
                    <TableCell>Recommendation</TableCell>
                    <TableCell>Severity</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {result.faulty_devices.map((device) => (
                    <TableRow key={device.device_id}>
                      <TableCell>{device.device_name}</TableCell>
                      <TableCell>{device.issue}</TableCell>
                      <TableCell>{device.root_cause}</TableCell>
                      <TableCell>{device.recommendation}</TableCell>
                      <TableCell>
                        <Chip label={device.severity} color={SEVERITY_COLOR[device.severity] ?? 'default'} size="small" />
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </TableContainer>
          )}
        </>
      )}
    </Box>
  )
}
