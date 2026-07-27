import type { LatLngBoundsExpression } from 'leaflet'
import { useEffect, useRef } from 'react'
import { useMap } from 'react-leaflet'

interface FitBoundsOnLoadProps {
  positions: [number, number][]
}

/**
 * Fits the map view once, the first time real positions arrive, rather
 * than defaulting to a hardcoded center — the current demo data has
 * towers on different continents, so a fixed center/zoom would be wrong
 * for real deployments regardless of what looked reasonable in dev.
 * Guarded by a ref so later re-renders (e.g. toggling a layer) don't
 * keep re-fitting and fighting the user's own pan/zoom.
 */
export function FitBoundsOnLoad({ positions }: FitBoundsOnLoadProps) {
  const map = useMap()
  const hasFitted = useRef(false)

  useEffect(() => {
    if (hasFitted.current || positions.length === 0) return
    const bounds: LatLngBoundsExpression = positions
    map.fitBounds(bounds, { padding: [40, 40] })
    hasFitted.current = true
  }, [map, positions])

  return null
}
