import { useState, type ReactNode } from 'react'
import { Bell, LogIn, LogOut, Menu, Moon, RefreshCw, ShieldCheck, Sun } from 'lucide-react'
import { LoginDialog } from '@/components/layout/LoginDialog'
import { Sidebar } from '@/components/layout/Sidebar'
import { DemoBadge } from '@/components/shared/DemoBadge'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { useAuth } from '@/context/AuthContext'
import { useRealtime } from '@/context/RealtimeContext'
import { useTheme } from '@/context/ThemeContext'

export function AppShell({ children }: { children: ReactNode }) {
  const [mobileOpen, setMobileOpen] = useState(false)
  const { theme, toggleTheme } = useTheme()
  const { user, isAuthenticated, openLoginModal, logout } = useAuth()
  const {
    status,
    error,
    isRefreshing,
    useMockMode,
    pollingIntervalMs,
    wsConnected,
    unacknowledgedAlertCount,
    refreshStatus,
  } = useRealtime()

  return (
    <div className="flex min-h-screen bg-[#f8fafc] text-slate-900 dark:bg-[#0b1220] dark:text-slate-100">
      <Sidebar mobileOpen={mobileOpen} onCloseMobile={() => setMobileOpen(false)} />

      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Utility Header */}
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-3 border-b border-slate-200 bg-white/90 px-4 backdrop-blur-md sm:px-6 dark:border-slate-800 dark:bg-[#0f172a]/90">
          <div className="flex items-center gap-3">
            <Button
              variant="outline"
              size="icon"
              className="lg:hidden"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation menu"
            >
              <Menu className="h-5 w-5" />
            </Button>

            <div className="flex flex-wrap items-center gap-2">
              {useMockMode || status?.isDemo ? (
                <DemoBadge label="DEMO MODE (SIMULATED)" />
              ) : (
                <Badge variant={error ? 'destructive' : 'default'}>
                  {error
                    ? 'LIVE API DISCONNECTED'
                    : wsConnected
                      ? 'LIVE WS + MQTT'
                      : 'LIVE FASTAPI'}
                </Badge>
              )}
              {unacknowledgedAlertCount > 0 ? (
                <Badge variant="warning">
                  <Bell className="h-3 w-3" />
                  <span>{unacknowledgedAlertCount} Alert</span>
                </Badge>
              ) : null}
              <span className="hidden text-xs text-slate-500 sm:inline dark:text-slate-400">
                {wsConnected && !useMockMode
                  ? 'Real-time WebSocket stream'
                  : `Polling every ${(pollingIntervalMs / 1000).toFixed(1)}s`}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <Button
              variant="ghost"
              size="icon"
              onClick={() => void refreshStatus()}
              title="Refresh device telemetry now"
              aria-label="Refresh device telemetry now"
            >
              <RefreshCw className={`h-4 w-4 ${isRefreshing ? 'animate-spin text-emerald-600' : ''}`} />
            </Button>

            <Button
              variant="ghost"
              size="icon"
              onClick={toggleTheme}
              title={theme === 'dark' ? 'Switch to Light theme' : 'Switch to Dark Navy theme'}
              aria-label="Toggle color theme"
            >
              {theme === 'dark' ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </Button>

            {isAuthenticated && user ? (
              <div className="flex items-center gap-2">
                <Badge variant="outline" className="hidden sm:inline-flex">
                  <ShieldCheck className="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400" />
                  <span>{user.username}</span>
                </Badge>
                <Button variant="outline" size="sm" onClick={() => void logout()}>
                  <LogOut className="h-3.5 w-3.5" />
                  <span className="hidden sm:inline">Sign Out</span>
                </Button>
              </div>
            ) : (
              <Button variant="outline" size="sm" onClick={openLoginModal}>
                <LogIn className="h-3.5 w-3.5" />
                <span>Admin Sign In</span>
              </Button>
            )}
          </div>
        </header>

        {/* Global Connection Alert Banner when Live Backend Fails */}
        {error && !useMockMode ? (
          <div className="border-b border-red-200 bg-red-50 px-4 py-2.5 text-xs text-red-700 sm:px-6 dark:border-red-900/60 dark:bg-red-950/50 dark:text-red-300">
            <span className="font-semibold">Backend Connection Error:</span> {error.message}
          </div>
        ) : null}

        {/* Main Content */}
        <main className="mx-auto w-full max-w-7xl flex-1 p-4 sm:p-6 lg:p-8">{children}</main>
      </div>

      <LoginDialog />
    </div>
  )
}

