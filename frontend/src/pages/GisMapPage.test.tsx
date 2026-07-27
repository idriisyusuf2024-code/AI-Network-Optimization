import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { GisMapPage } from './GisMapPage'
import type { CoverageResponse, NetworkMapResponse } from './gisTypes'

const { fetchNetworkMapMock, fetchCoverageMock, fetchInterferenceHeatmapMock } = vi.hoisted(() => ({
  fetchNetworkMapMock: vi.fn(),
  fetchCoverageMock: vi.fn(),
  fetchInterferenceHeatmapMock: vi.fn(),
}))

vi.mock('@/api/gis', () => ({
  fetchNetworkMap: fetchNetworkMapMock,
  fetchCoverage: fetchCoverageMock,
  fetchInterferenceHeatmap: fetchInterferenceHeatmapMock,
}))

// react-leaflet needs a real browser layout engine it doesn't have in
// jsdom; these stand-ins let us test our own layer-toggle/state logic
// without asserting on Leaflet's internals (mirrors how DashboardPage's
// tests mock the API layer rather than re-testing MUI itself).
vi.mock('react-leaflet', () => ({
  MapContainer: ({ children }: { children: React.ReactNode }) => <div data-testid="map-container">{children}</div>,
  TileLayer: () => null,
  CircleMarker: ({ children }: { children: React.ReactNode }) => <div data-testid="circle-marker">{children}</div>,
  Popup: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  GeoJSON: () => <div data-testid="geojson-layer" />,
  useMap: () => ({ fitBounds: vi.fn(), removeLayer: vi.fn() }),
}))

vi.mock('@/components/HeatmapLayer', () => ({ HeatmapLayer: () => <div data-testid="heatmap-layer" /> }))
vi.mock('@/components/FitBoundsOnLoad', () => ({ FitBoundsOnLoad: () => null }))

const networkMap: NetworkMapResponse = {
  type: 'FeatureCollection',
  features: [
    {
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [-97.74, 30.27] },
      properties: { layer: 'tower', id: 1, name: 'Tower A', status: 'active' },
    },
    {
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [-97.75, 30.28] },
      properties: { layer: 'tower', id: 2, name: 'Tower B', status: 'offline' },
    },
    {
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [-97.741, 30.271] },
      properties: { layer: 'device', id: 10, name: 'AP-01', status: 'online', sector_id: 1 },
    },
    {
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [-97.742, 30.272] },
      properties: { layer: 'device', id: 11, name: 'AP-02', status: 'unknown', sector_id: 1 },
    },
    {
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [-97.743, 30.273] },
      properties: { layer: 'device', id: 12, name: 'AP-03', status: 'offline', sector_id: 2 },
    },
    {
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [-97.744, 30.274] },
      properties: { layer: 'subscriber', id: 20, name: 'Jane Doe', status: 'active', sector_id: 1 },
    },
  ],
}

const coverage: CoverageResponse = {
  type: 'FeatureCollection',
  features: [
    {
      type: 'Feature',
      geometry: { type: 'Polygon', coordinates: [[[-97.74, 30.27]]] },
      properties: { layer: 'coverage', sector_id: 1, sector_name: 'Sector A', tower_site_id: 1 },
    },
  ],
}

function renderGisMapPage() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={queryClient}>
      <GisMapPage />
    </QueryClientProvider>,
  )
}

beforeEach(() => {
  fetchNetworkMapMock.mockReset()
  fetchCoverageMock.mockReset()
  fetchInterferenceHeatmapMock.mockReset()
})

describe('GisMapPage', () => {
  it('shows a loading spinner initially', () => {
    fetchNetworkMapMock.mockReturnValue(new Promise(() => {}))
    fetchCoverageMock.mockReturnValue(new Promise(() => {}))

    renderGisMapPage()

    expect(screen.getByRole('progressbar')).toBeInTheDocument()
  })

  it('shows an error state when the network map fails to load', async () => {
    fetchNetworkMapMock.mockRejectedValue(new Error('network down'))
    fetchCoverageMock.mockResolvedValue(coverage)

    renderGisMapPage()

    expect(await screen.findByText(/failed to load the network map/i)).toBeInTheDocument()
  })

  it('renders layer checkboxes with correct feature counts', async () => {
    fetchNetworkMapMock.mockResolvedValue(networkMap)
    fetchCoverageMock.mockResolvedValue(coverage)

    renderGisMapPage()

    expect(await screen.findByLabelText(/towers \(2\)/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/devices \(3\)/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/subscribers \(1\)/i)).toBeInTheDocument()
    expect(screen.getByLabelText(/coverage areas \(1\)/i)).toBeInTheDocument()
  })

  it('renders one marker per feature and hides a layer when its checkbox is unticked', async () => {
    fetchNetworkMapMock.mockResolvedValue(networkMap)
    fetchCoverageMock.mockResolvedValue(coverage)
    const user = userEvent.setup()

    renderGisMapPage()

    await screen.findByLabelText(/towers \(2\)/i)
    const map = screen.getByTestId('map-container')
    expect(within(map).getAllByTestId('circle-marker')).toHaveLength(6) // 2 towers + 3 devices + 1 subscriber

    await user.click(screen.getByLabelText(/towers \(2\)/i))

    expect(within(map).getAllByTestId('circle-marker')).toHaveLength(4) // towers hidden
  })

  it('shows the heatmap layer and hours selector only once enabled', async () => {
    fetchNetworkMapMock.mockResolvedValue(networkMap)
    fetchCoverageMock.mockResolvedValue(coverage)
    fetchInterferenceHeatmapMock.mockResolvedValue({ hours: 24, points: [] })
    const user = userEvent.setup()

    renderGisMapPage()

    await screen.findByLabelText(/towers \(2\)/i)
    expect(screen.queryByTestId('heatmap-layer')).not.toBeInTheDocument()
    expect(screen.queryByText('24 hours')).not.toBeInTheDocument()

    await user.click(screen.getByLabelText(/interference heatmap/i))

    expect(await screen.findByTestId('heatmap-layer')).toBeInTheDocument()
    expect(screen.getByText('24 hours')).toBeInTheDocument()
  })

  it('renders the status legend', async () => {
    fetchNetworkMapMock.mockResolvedValue(networkMap)
    fetchCoverageMock.mockResolvedValue(coverage)

    renderGisMapPage()

    expect(await screen.findByText(/healthy \(active \/ online\)/i)).toBeInTheDocument()
    expect(screen.getByText(/down \(offline \/ cancelled\)/i)).toBeInTheDocument()
  })
})
