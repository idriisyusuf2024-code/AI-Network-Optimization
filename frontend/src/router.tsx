import { createBrowserRouter } from 'react-router'
import { ProtectedRoute } from '@/auth/ProtectedRoute'
import { CAN_RUN_AI_ANALYSIS, RF_ENGINEER_OR_ABOVE } from '@/auth/permissions'
import { AppShell } from '@/components/AppShell'
import { AutomationJobsPage } from '@/pages/AutomationJobsPage'
import { CustomersPage } from '@/pages/CustomersPage'
import { DashboardPage } from '@/pages/DashboardPage'
import { DevicesPage } from '@/pages/DevicesPage'
import { ExecutiveSummaryPage } from '@/pages/ExecutiveSummaryPage'
import { GisMapPage } from '@/pages/GisMapPage'
import { LoginPage } from '@/pages/LoginPage'
import { NetworkInsightsPage } from '@/pages/NetworkInsightsPage'
import { NocAlertsPage } from '@/pages/NocAlertsPage'
import { NotificationsPage } from '@/pages/NotificationsPage'
import { RecommendationsPage } from '@/pages/RecommendationsPage'
import { ReportsPage } from '@/pages/ReportsPage'
import { SimulationPage } from '@/pages/SimulationPage'

export const router = createBrowserRouter([
  { path: '/login', element: <LoginPage /> },
  {
    path: '/',
    element: (
      <ProtectedRoute>
        <AppShell />
      </ProtectedRoute>
    ),
    children: [
      { index: true, element: <DashboardPage /> },
      { path: 'gis', element: <GisMapPage /> },
      { path: 'devices', element: <DevicesPage /> },
      { path: 'customers', element: <CustomersPage /> },
      {
        path: 'executive-summary',
        element: (
          <ProtectedRoute allowedRoles={['super_admin', 'administrator', 'executive']}>
            <ExecutiveSummaryPage />
          </ProtectedRoute>
        ),
      },
      {
        path: 'noc-alerts',
        element: (
          <ProtectedRoute allowedRoles={['super_admin', 'administrator', 'noc_engineer']}>
            <NocAlertsPage />
          </ProtectedRoute>
        ),
      },
      { path: 'recommendations', element: <RecommendationsPage /> },
      {
        path: 'simulation',
        element: (
          <ProtectedRoute allowedRoles={RF_ENGINEER_OR_ABOVE}>
            <SimulationPage />
          </ProtectedRoute>
        ),
      },
      { path: 'automation-jobs', element: <AutomationJobsPage /> },
      { path: 'notifications', element: <NotificationsPage /> },
      { path: 'reports', element: <ReportsPage /> },
      {
        path: 'insights',
        element: (
          <ProtectedRoute allowedRoles={CAN_RUN_AI_ANALYSIS}>
            <NetworkInsightsPage />
          </ProtectedRoute>
        ),
      },
    ],
  },
])
