/**
 * Hand-typed, same reason as `dashboardTypes.ts`: `NetworkMapView`,
 * `CoverageView`, and `InterferenceHeatmapView` (`apps/gis/views.py`) are
 * plain `APIView`s with no `serializer_class` DRF can introspect, so the
 * OpenAPI schema — and therefore `openapi-typescript`'s codegen — has no
 * idea what they return. Shapes confirmed by reading `apps/gis/views.py`
 * and `apps/gis/services/heatmap.py` directly.
 */

export type TowerOrSectorStatus = 'active' | 'maintenance' | 'offline' | 'decommissioned'
export type DeviceStatus = 'online' | 'offline' | 'unknown' | 'decommissioned'
export type SubscriberStatus = 'active' | 'suspended' | 'cancelled' | 'pending_install'

interface TowerProperties {
  layer: 'tower'
  id: number
  name: string
  status: TowerOrSectorStatus
}

interface DeviceProperties {
  layer: 'device'
  id: number
  name: string
  status: DeviceStatus
  sector_id: number | null
}

interface SubscriberProperties {
  layer: 'subscriber'
  id: number
  name: string
  status: SubscriberStatus
  sector_id: number | null
}

export type NetworkMapFeatureProperties = TowerProperties | DeviceProperties | SubscriberProperties

export interface NetworkMapResponse {
  type: 'FeatureCollection'
  features: GeoJSON.Feature<GeoJSON.Point, NetworkMapFeatureProperties>[]
}

export interface CoverageFeatureProperties {
  layer: 'coverage'
  sector_id: number
  sector_name: string
  tower_site_id: number
}

export interface CoverageResponse {
  type: 'FeatureCollection'
  features: GeoJSON.Feature<GeoJSON.Polygon, CoverageFeatureProperties>[]
}

export interface HeatmapPoint {
  lat: number
  lon: number
  weight: number
  event_count: number
  sector_id: number | null
  device_id: number | null
}

export interface HeatmapResponse {
  hours: number
  points: HeatmapPoint[]
}

/**
 * One legend across all three point layers: color always means status.
 * Layer *type* is distinguished by marker radius instead (see
 * `GisMapPage.tsx`), so this doesn't need to be a combinatorial
 * color-per-layer-per-status scheme.
 */
const HEALTHY = '#2e7d32' // active / online
const CAUTION = '#ed6c02' // maintenance / suspended
const DOWN = '#d32f2f' // offline / cancelled
const UNKNOWN = '#757575' // unknown / decommissioned / pending_install

export function statusColor(status: string): string {
  switch (status) {
    case 'active':
    case 'online':
      return HEALTHY
    case 'maintenance':
    case 'suspended':
      return CAUTION
    case 'offline':
    case 'cancelled':
      return DOWN
    default:
      return UNKNOWN
  }
}
