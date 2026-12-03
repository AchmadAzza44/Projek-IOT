import {
  Activity,
  CalendarClock,
  Cpu,
  History,
  LayoutDashboard,
  Radio,
  Server,
  Settings,
  Shield,
  ThermometerSun,
  X,
} from 'lucide-react'
import { NavLink } from 'react-router-dom'
import { StatusIndicator } from '@/components/shared/StatusIndicator'
import { useRealtime } from '@/context/RealtimeContext'
import { cn, formatRelativeTime, formatShortTime } from '@/lib/utils'

interface NavItem {
  to: string
  label: string
  icon: typeof LayoutDashboard
  end?: boolean
}

const NAV_ITEMS: NavItem[] = [
  { to: '/', label: 'Overview', icon: LayoutDashboard, end: true },
  { to: '/device', label: 'Device Monitoring', icon: Cpu },
  { to: '/environment', label: 'Environmental Data', icon: ThermometerSun },
  { to: '/schedules', label: 'Automation Schedule', icon: CalendarClock },
  { to: '/activity', label: 'Activity History', icon: History },
  { to: '/settings', label: 'Settings', icon: Settings },
]

interface SidebarProps {
  mobileOpen: boolean
  onCloseMobile: () => void
}

export function Sidebar({ mobileOpen, onCloseMobile }: SidebarProps) {
  const { status, error, lastUpdatedAt } = useRealtime()

  const espOnline = Boolean(status?.esp32Online)
  const backendConnected = Boolean(status?.backendConnected && !error)

  const sidebarContent = (
    <div className="flex h-full flex-col border-r border-slate-200 bg-white dark:border-slate-800 dark:bg-[#0f172a]">
      {/* Brand Header */}
      <div className="flex h-16 items-center justify-between border-b border-slate-200 px-5 dark:border-slate-800">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-emerald-600 text-white shadow-xs dark:bg-emerald-500 dark:text-slate-950">
            <Shield className="h-5 w-5" />
          </div>
          <div className="leading-tight">
            <p className="text-sm font-bold tracking-tight text-slate-900 dark:text-slate-100">
              SMART MOSQUITO IoT
            </p>
            <p className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
              ESP32 Repellent Control
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={onCloseMobile}
          aria-label="Close navigation menu"
          className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 lg:hidden dark:text-slate-400 dark:hover:bg-slate-800"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      {/* Navigation Links */}
      <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4" aria-label="Primary Navigation">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              onClick={onCloseMobile}
              className={({ isActive }) =>
                cn(
                  'flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors',
                  isActive
                    ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300'
                    : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800/70 dark:hover:text-slate-100',
                )
              }
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span>{item.label}</span>
            </NavLink>
          )
        })}
      </nav>

      {/* Bottom Device Connectivity Panel */}
      <div className="border-t border-slate-200 bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-900/50">
        <p className="mb-2.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
          System Connection
        </p>
        <div className="space-y-2.5 text-xs">
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 text-slate-600 dark:text-slate-400">
              <Radio className="h-3.5 w-3.5" />
              ESP32
            </span>
            <StatusIndicator
              tone={espOnline ? 'active' : 'error'}
              label={espOnline ? 'Online' : 'Offline'}
              pulse={espOnline}
            />
          </div>

          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 text-slate-600 dark:text-slate-400">
              <Server className="h-3.5 w-3.5" />
              Backend
            </span>
            <StatusIndicator
              tone={backendConnected ? 'active' : 'error'}
              label={backendConnected ? 'Connected' : 'Disconnected'}
            />
          </div>

          <div className="flex items-center justify-between gap-2 pt-1 border-t border-slate-200/80 dark:border-slate-800">
            <span className="inline-flex items-center gap-1.5 text-slate-500 dark:text-slate-400">
              <Activity className="h-3.5 w-3.5" />
              Last Data
            </span>
            <span
              className="font-mono-num text-[11px] font-medium text-slate-700 dark:text-slate-300"
              title={status?.lastDataReceivedAt ?? lastUpdatedAt ?? undefined}
            >
              {status?.lastDataReceivedAt
                ? `${formatShortTime(status.lastDataReceivedAt)} (${formatRelativeTime(status.lastDataReceivedAt)})`
                : formatRelativeTime(lastUpdatedAt)}
            </span>
          </div>
        </div>
      </div>
    </div>
  )

  return (
    <>
      {/* Desktop Fixed Sidebar */}
      <aside className="hidden w-64 shrink-0 lg:block">{sidebarContent}</aside>

      {/* Mobile Navigation Drawer */}
      {mobileOpen ? (
        <div className="fixed inset-0 z-50 flex lg:hidden" role="dialog" aria-modal="true">
          <div
            className="fixed inset-0 bg-slate-950/50 backdrop-blur-[2px]"
            onClick={onCloseMobile}
          />
          <div className="relative z-10 w-72 max-w-[85vw]">{sidebarContent}</div>
        </div>
      ) : null}
    </>
  )
}

