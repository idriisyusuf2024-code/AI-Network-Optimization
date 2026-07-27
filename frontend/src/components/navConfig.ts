import AssessmentIcon from '@mui/icons-material/Assessment'
import AutoAwesomeIcon from '@mui/icons-material/AutoAwesome'
import DashboardIcon from '@mui/icons-material/Dashboard'
import MapIcon from '@mui/icons-material/Map'
import NotificationsIcon from '@mui/icons-material/Notifications'
import PeopleIcon from '@mui/icons-material/People'
import PlayCircleIcon from '@mui/icons-material/PlayCircle'
import RouterIcon from '@mui/icons-material/Router'
import RuleIcon from '@mui/icons-material/Rule'
import SettingsSuggestIcon from '@mui/icons-material/SettingsSuggest'
import TrendingUpIcon from '@mui/icons-material/TrendingUp'
import WarningIcon from '@mui/icons-material/Warning'
import type { SvgIconComponent } from '@mui/icons-material'
import { CAN_RUN_AI_ANALYSIS, RF_ENGINEER_OR_ABOVE } from '@/auth/permissions'
import type { Role } from '@/auth/types'

export interface NavItem {
  label: string
  path: string
  icon: SvgIconComponent
  /** Omit for "any authenticated role" — mirrors the backend's own `HasRole`/`IsNOCOrAbove` pattern. */
  allowedRoles?: Role[]
}

export const navItems: NavItem[] = [
  { label: 'Network Overview', path: '/', icon: DashboardIcon },
  {
    label: 'Executive Summary',
    path: '/executive-summary',
    icon: TrendingUpIcon,
    allowedRoles: ['super_admin', 'administrator', 'executive'],
  },
  {
    label: 'NOC Alerts',
    path: '/noc-alerts',
    icon: WarningIcon,
    allowedRoles: ['super_admin', 'administrator', 'noc_engineer'],
  },
  { label: 'Network Map', path: '/gis', icon: MapIcon },
  // View is IsAuthenticated on the backend too (ReadOnlyOrWriteCapable's
  // SAFE_METHODS passthrough) — Add/Edit/Delete are gated inside the page.
  { label: 'Devices', path: '/devices', icon: RouterIcon },
  { label: 'Customers', path: '/customers', icon: PeopleIcon },
  // View is IsAuthenticated on the backend too — not role-gated here;
  // approve/reject/create-job actions inside the page are gated instead.
  { label: 'Recommendations', path: '/recommendations', icon: RuleIcon },
  {
    label: 'Simulation',
    path: '/simulation',
    icon: SettingsSuggestIcon,
    allowedRoles: RF_ENGINEER_OR_ABOVE,
  },
  // Same as Recommendations — view is IsAuthenticated, actions are gated inside the page.
  { label: 'Automation Jobs', path: '/automation-jobs', icon: PlayCircleIcon },
  // Personal notification history — not operationally role-gated, every role has their own.
  { label: 'Notifications', path: '/notifications', icon: NotificationsIcon },
  // View is IsAuthenticated on the backend too — the Generate action is gated inside the page.
  { label: 'Reports', path: '/reports', icon: AssessmentIcon },
  // Unlike Recommendations/Reports, this is role-gated at the nav/route
  // level too — there's no meaningful read-only view of someone else's
  // on-demand AI analysis to show a lesser role.
  { label: 'AI Insights', path: '/insights', icon: AutoAwesomeIcon, allowedRoles: CAN_RUN_AI_ANALYSIS },
]
