import L from 'leaflet'
import 'leaflet.heat'
import { useEffect } from 'react'
import { useMap } from 'react-leaflet'
import type { HeatmapPoint } from '@/pages/gisTypes'

interface HeatmapLayerProps {
  points: HeatmapPoint[]
}

/**
 * react-leaflet has no built-in heatmap primitive, so this wraps the
 * `leaflet.heat` plugin imperatively via `useMap()` — the standard way
 * to bridge a plain-Leaflet plugin into react-leaflet.
 */
export function HeatmapLayer({ points }: HeatmapLayerProps) {
  const map = useMap()

  useEffect(() => {
    if (points.length === 0) return undefined

    const maxWeight = Math.max(...points.map((p) => p.weight))
    const heatPoints: [number, number, number][] = points.map((p) => [
      p.lat,
      p.lon,
      maxWeight > 0 ? p.weight / maxWeight : 0,
    ])

    const heatLayer = L.heatLayer(heatPoints, { radius: 25, blur: 20, maxZoom: 17 })
    heatLayer.addTo(map)

    return () => {
      map.removeLayer(heatLayer)
    }
  }, [map, points])

  return null
}
