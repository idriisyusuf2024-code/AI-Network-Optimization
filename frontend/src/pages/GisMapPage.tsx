import 'leaflet/dist/leaflet.css'
import { useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import {
  Alert,
  Box,
  Checkbox,
  CircularProgress,
  FormControlLabel,
  FormGroup,
  MenuItem,
  Paper,
  Select,
  Stack,
  Typography,
} from '@mui/material'
import { CircleMarker, GeoJSON, MapContainer, Popup, TileLayer } from 'react-leaflet'
import { fetchCoverage, fetchInterferenceHeatmap, fetchNetworkMap } from '@/api/gis'
import { FitBoundsOnLoad } from '@/components/FitBoundsOnLoad'
import { HeatmapLayer } from '@/components/HeatmapLayer'
import { statusColor } from './gisTypes'
import type { NetworkMapFeatureProperties } from './gisTypes'

const LAYER_RADIUS: Record<NetworkMapFeatureProperties['layer'], number> = {
  tower: 10,
  device: 6,
  subscriber: 4,
}

const HOURS_OPTIONS = [
  { label: '24 hours', value: 24 },
  { label: '7 days', value: 168 },
  { label: '30 days', value: 720 },
]

function LegendRow({ color, label }: { color: string; label: string }) {
  return (
    <Stack direction="row" spacing={1} sx={{ alignItems: 'center' }}>
      <Box sx={{ width: 12, height: 12, borderRadius: '50%', bgcolor: color }} />
      <Typography variant="caption">{label}</Typography>
    </Stack>
  )
}

export function GisMapPage() {
  const [showTowers, setShowTowers] = useState(true)
  const [showDevices, setShowDevices] = useState(true)
  const [showSubscribers, setShowSubscribers] = useState(true)
  const [showCoverage, setShowCoverage] = useState(true)
  const [showHeatmap, setShowHeatmap] = useState(false)
  const [heatmapHours, setHeatmapHours] = useState(24)

  const networkMapQuery = useQuery({ queryKey: ['gis', 'network-map'], queryFn: fetchNetworkMap })
  const coverageQuery = useQuery({ queryKey: ['gis', 'coverage'], queryFn: fetchCoverage })
  const heatmapQuery = useQuery({
    queryKey: ['gis', 'interference-heatmap', heatmapHours],
    queryFn: () => fetchInterferenceHeatmap(heatmapHours),
    enabled: showHeatmap,
  })

  const featuresByLayer = useMemo(() => {
    const features = networkMapQuery.data?.features ?? []
    return {
      tower: features.filter((f) => f.properties.layer === 'tower'),
      device: features.filter((f) => f.properties.layer === 'device'),
      subscriber: features.filter((f) => f.properties.layer === 'subscriber'),
    }
  }, [networkMapQuery.data])

  const allPositions = useMemo<[number, number][]>(() => {
    const features = networkMapQuery.data?.features ?? []
    return features.map((f): [number, number] => {
      const [lon, lat] = f.geometry.coordinates
      return [lat, lon]
    })
  }, [networkMapQuery.data])

  if (networkMapQuery.isLoading) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', mt: 8 }}>
        <CircularProgress />
      </Box>
    )
  }

  if (networkMapQuery.isError) {
    return (
      <Alert severity="error">
        Failed to load the network map: {(networkMapQuery.error as Error).message}
      </Alert>
    )
  }

  return (
    <Box sx={{ height: 'calc(100vh - 112px)' }}>
      <Typography variant="h5" sx={{ mb: 2 }}>
        Network Map
      </Typography>

      <Box sx={{ position: 'relative', height: 'calc(100% - 48px)' }}>
        <MapContainer center={[20, 0]} zoom={2} style={{ height: '100%', width: '100%', borderRadius: 8 }}>
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />
          <FitBoundsOnLoad positions={allPositions} />

          {showTowers &&
            featuresByLayer.tower.map((feature) => (
              <CircleMarker
                key={`tower-${feature.properties.id}`}
                center={[feature.geometry.coordinates[1], feature.geometry.coordinates[0]]}
                radius={LAYER_RADIUS.tower}
                pathOptions={{ color: statusColor(feature.properties.status), fillOpacity: 0.8 }}
              >
                <Popup>
                  <strong>{feature.properties.name}</strong>
                  <br />
                  Tower · {feature.properties.status}
                </Popup>
              </CircleMarker>
            ))}

          {showDevices &&
            featuresByLayer.device.map((feature) => (
              <CircleMarker
                key={`device-${feature.properties.id}`}
                center={[feature.geometry.coordinates[1], feature.geometry.coordinates[0]]}
                radius={LAYER_RADIUS.device}
                pathOptions={{ color: statusColor(feature.properties.status), fillOpacity: 0.8 }}
              >
                <Popup>
                  <strong>{feature.properties.name}</strong>
                  <br />
                  Device · {feature.properties.status}
                </Popup>
              </CircleMarker>
            ))}

          {showSubscribers &&
            featuresByLayer.subscriber.map((feature) => (
              <CircleMarker
                key={`subscriber-${feature.properties.id}`}
                center={[feature.geometry.coordinates[1], feature.geometry.coordinates[0]]}
                radius={LAYER_RADIUS.subscriber}
                pathOptions={{ color: statusColor(feature.properties.status), fillOpacity: 0.8 }}
              >
                <Popup>
                  <strong>{feature.properties.name}</strong>
                  <br />
                  Subscriber · {feature.properties.status}
                </Popup>
              </CircleMarker>
            ))}

          {showCoverage && coverageQuery.data && (
            <GeoJSON
              key="coverage"
              data={coverageQuery.data}
              style={{ color: '#1565c0', fillColor: '#42a5f5', fillOpacity: 0.2, weight: 1 }}
              onEachFeature={(feature, layer) => {
                layer.bindPopup(`Sector: ${feature.properties.sector_name}`)
              }}
            />
          )}

          {showHeatmap && heatmapQuery.data && <HeatmapLayer points={heatmapQuery.data.points} />}
        </MapContainer>

        <Paper sx={{ position: 'absolute', top: 10, right: 10, p: 2, zIndex: 1000, minWidth: 220 }}>
          <Typography variant="subtitle2" sx={{ mb: 1 }}>
            Layers
          </Typography>
          <FormGroup>
            <FormControlLabel
              control={<Checkbox checked={showTowers} onChange={(e) => setShowTowers(e.target.checked)} />}
              label={`Towers (${featuresByLayer.tower.length})`}
            />
            <FormControlLabel
              control={<Checkbox checked={showDevices} onChange={(e) => setShowDevices(e.target.checked)} />}
              label={`Devices (${featuresByLayer.device.length})`}
            />
            <FormControlLabel
              control={<Checkbox checked={showSubscribers} onChange={(e) => setShowSubscribers(e.target.checked)} />}
              label={`Subscribers (${featuresByLayer.subscriber.length})`}
            />
            <FormControlLabel
              control={<Checkbox checked={showCoverage} onChange={(e) => setShowCoverage(e.target.checked)} />}
              label={`Coverage areas (${coverageQuery.data?.features.length ?? 0})`}
            />
            <FormControlLabel
              control={<Checkbox checked={showHeatmap} onChange={(e) => setShowHeatmap(e.target.checked)} />}
              label="Interference heatmap"
            />
          </FormGroup>

          {showHeatmap && (
            <Select
              size="small"
              fullWidth
              value={heatmapHours}
              onChange={(e) => setHeatmapHours(Number(e.target.value))}
              sx={{ mt: 1 }}
            >
              {HOURS_OPTIONS.map((opt) => (
                <MenuItem key={opt.value} value={opt.value}>
                  {opt.label}
                </MenuItem>
              ))}
            </Select>
          )}

          <Typography variant="subtitle2" sx={{ mt: 2, mb: 1 }}>
            Status legend
          </Typography>
          <Stack spacing={0.5}>
            <LegendRow color={statusColor('active')} label="Healthy (active / online)" />
            <LegendRow color={statusColor('maintenance')} label="Caution (maintenance / suspended)" />
            <LegendRow color={statusColor('offline')} label="Down (offline / cancelled)" />
            <LegendRow color={statusColor('unknown')} label="Unknown / decommissioned" />
          </Stack>
        </Paper>
      </Box>
    </Box>
  )
}
