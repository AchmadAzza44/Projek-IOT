import { useState } from 'react'
import {
  CheckCircle2,
  Lock,
  LogIn,
  LogOut,
  Moon,
  Server,
  ShieldCheck,
  Sun,
  Wifi,
} from 'lucide-react'
import { toast } from 'sonner'
import { DemoBadge } from '@/components/shared/DemoBadge'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Switch } from '@/components/ui/switch'
import { env } from '@/config/env'
import { useAuth } from '@/context/AuthContext'
import { useRealtime } from '@/context/RealtimeContext'
import { useTheme } from '@/context/ThemeContext'
import { statusApiService } from '@/services/api/statusService'

export function SettingsPage() {
  const { theme, setTheme } = useTheme()
  const { user, isAuthenticated, openLoginModal, logout } = useAuth()
  const {
    useMockMode,
    setUseMockMode,
    pollingIntervalMs,
    setPollingIntervalMs,
    transport,
  } = useRealtime()

  const [testingApi, setTestingApi] = useState(false)

  async function handleTestBackend() {
    setTestingApi(true)
    try {
      const res = await statusApiService.getStatus()
      toast.success(`FastAPI reachable! Device ${res.deviceId} reported status.`)
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Unable to connect to FastAPI'
      toast.error(msg)
    } finally {
      setTestingApi(false)
    }
  }

  function handleToggleMockMode(nextMock: boolean) {
    if (!isAuthenticated) {
      toast.info('Please sign in as Admin to change API data source settings.')
      openLoginModal()
      return
    }
    setUseMockMode(nextMock)
    toast.success(
      nextMock
        ? 'Switched to isolated Demo Mode (simulated telemetry).'
        : 'Switched to Live FastAPI REST backend.',
    )
  }

  return (
    <div className="space-y-6">
      <div>
        <div className="flex flex-wrap items-center gap-2.5">
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100">
            Settings
          </h1>
          {useMockMode ? <DemoBadge /> : null}
        </div>
        <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
          Manage admin authentication, FastAPI integration, polling cadence, and appearance.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Admin Authentication */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
              Admin Authentication
            </CardTitle>
            <CardDescription>
              Protected session required before issuing device commands or editing schedules.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="flex items-center justify-between rounded-xl border border-slate-200 p-4 dark:border-slate-800">
              <div>
                <p className="text-sm font-semibold">
                  {isAuthenticated && user ? `Signed in as ${user.username}` : 'Guest (Read-Only)'}
                </p>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  {isAuthenticated
                    ? 'Role: Administrator • Controls unlocked'
                    : 'Sign in to enable ON/OFF relay and schedule controls'}
                </p>
              </div>
              {isAuthenticated ? (
                <Button variant="outline" size="sm" onClick={() => void logout()}>
                  <LogOut className="h-4 w-4" />
                  Sign Out
                </Button>
              ) : (
                <Button size="sm" onClick={openLoginModal}>
                  <LogIn className="h-4 w-4" />
                  Sign In
                </Button>
              )}
            </div>
          </CardContent>
        </Card>

        {/* Appearance */}
        <Card>
          <CardHeader>
            <CardTitle>Appearance &amp; Theme</CardTitle>
            <CardDescription>
              Choose between crisp off-white and dark navy commercial dashboard themes.
            </CardDescription>
          </CardHeader>
          <CardContent className="grid grid-cols-2 gap-3">
            <button
              type="button"
              onClick={() => setTheme('light')}
              className={`flex items-center gap-3 rounded-xl border p-4 text-left transition-all cursor-pointer ${
                theme === 'light'
                  ? 'border-emerald-500 bg-emerald-50/50 text-emerald-800 dark:bg-emerald-950/30 dark:text-emerald-300'
                  : 'border-slate-200 hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-slate-800/40'
              }`}
            >
              <Sun className="h-5 w-5 text-amber-500" />
              <div>
                <p className="text-sm font-semibold">Light</p>
                <p className="text-xs text-slate-500 dark:text-slate-400">Clean off-white</p>
              </div>
            </button>

            <button
              type="button"
              onClick={() => setTheme('dark')}
              className={`flex items-center gap-3 rounded-xl border p-4 text-left transition-all cursor-pointer ${
                theme === 'dark'
                  ? 'border-emerald-500 bg-emerald-50/50 text-emerald-800 dark:bg-emerald-950/30 dark:text-emerald-300'
                  : 'border-slate-200 hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-slate-800/40'
              }`}
            >
              <Moon className="h-5 w-5 text-sky-400" />
              <div>
                <p className="text-sm font-semibold">Dark Navy</p>
                <p className="text-xs text-slate-500 dark:text-slate-400">Low-glare NOC</p>
              </div>
            </button>
          </CardContent>
        </Card>

        {/* Backend & Real-Time Polling */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Server className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
              FastAPI &amp; Real-Time Transport
            </CardTitle>
            <CardDescription>
              Configured via <code className="font-mono-num">VITE_API_BASE_URL</code> and{' '}
              <code className="font-mono-num">usePolling</code> transport layer.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="space-y-1.5 rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 text-xs dark:border-slate-800 dark:bg-slate-900/50">
              <div className="flex items-center justify-between gap-2">
                <span className="text-slate-500 dark:text-slate-400">API Base URL</span>
                <span className="font-mono-num font-semibold">
                  {env.apiBaseUrl || 'Same-Origin HTTPS Proxy'}
                </span>
              </div>
              <div className="flex items-center justify-between gap-2">
                <span className="text-slate-500 dark:text-slate-400">WebSocket Endpoint</span>
                <span className="font-mono-num text-[11px]">{env.wsStatusUrl}</span>
              </div>
              <div className="flex items-center justify-between gap-2">
                <span className="text-slate-500 dark:text-slate-400">Transport Layer</span>
                <span className="font-medium">{transport.description}</span>
              </div>
            </div>

            <div className="flex items-center justify-between rounded-xl border border-slate-200 p-4 dark:border-slate-800">
              <div>
                <p className="text-sm font-semibold">Isolated Demo Mode</p>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Use simulated ESP32 data when FastAPI backend is offline
                </p>
              </div>
              <Switch
                checked={useMockMode}
                onCheckedChange={handleToggleMockMode}
                aria-label="Toggle Demo Mode"
              />
            </div>

            <div className="flex items-center justify-between gap-4">
              <div>
                <p className="text-sm font-medium">Polling Interval</p>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Recommended 2–3s with automatic request cancellation
                </p>
              </div>
              <Select
                value={String(pollingIntervalMs)}
                onValueChange={(val) => setPollingIntervalMs(Number.parseInt(val, 10))}
              >
                <SelectTrigger className="w-32">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="2000">2.0 sec</SelectItem>
                  <SelectItem value="2500">2.5 sec</SelectItem>
                  <SelectItem value="3000">3.0 sec</SelectItem>
                  <SelectItem value="5000">5.0 sec</SelectItem>
                </SelectContent>
              </Select>
            </div>

            <Button
              variant="outline"
              className="w-full"
              onClick={() => void handleTestBackend()}
              disabled={testingApi}
            >
              {testingApi ? 'Probing FastAPI...' : 'Test Live FastAPI Connection (/api/status)'}
            </Button>
          </CardContent>
        </Card>

        {/* Security Posture */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Lock className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
              Security &amp; Safety Guarantees
            </CardTitle>
            <CardDescription>
              Client-side architectural safeguards for commercial IoT deployment.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 text-xs text-slate-600 dark:text-slate-300">
            <div className="flex items-start gap-2.5 rounded-lg border border-slate-200/80 p-3 dark:border-slate-800">
              <Wifi className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600 dark:text-emerald-400" />
              <div>
                <p className="font-semibold text-slate-900 dark:text-slate-100">
                  Zero ESP32 Wi-Fi Credentials in Frontend
                </p>
                <p className="mt-0.5">
                  Only public link metadata (SSID &amp; RSSI) is displayed. Passwords remain
                  isolated inside ESP32 NVS.
                </p>
              </div>
            </div>

            <div className="flex items-start gap-2.5 rounded-lg border border-slate-200/80 p-3 dark:border-slate-800">
              <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600 dark:text-emerald-400" />
              <div>
                <p className="font-semibold text-slate-900 dark:text-slate-100">
                  No Hardcoded API Secrets &amp; Confirmed Commands
                </p>
                <p className="mt-0.5">
                  Bearer tokens are stored only for the active session, all control commands require
                  confirmation, and state updates wait for FastAPI validation.
                </p>
              </div>
            </div>

            <div className="flex items-center justify-between pt-1">
              <span className="text-slate-500 dark:text-slate-400">Admin Session Gate</span>
              <Badge variant={isAuthenticated ? 'default' : 'secondary'}>
                {isAuthenticated ? 'Active' : 'Locked'}
              </Badge>
            </div>
          </CardContent>
        </Card>
      </div>
    </div>
  )
}

