import { useEffect, useState } from 'react'
import {
  Activity,
  AlertTriangle,
  Bell,
  CalendarClock,
  Check,
  Droplets,
  Flame,
  Lock,
  Power,
  PowerOff,
  Radio,
  Thermometer,
  Wifi,
  WifiOff,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import { toast } from 'sonner'
import { ConfirmActionDialog } from '@/components/shared/ConfirmActionDialog'
import { DemoBadge } from '@/components/shared/DemoBadge'
import { StatusIndicator, type IndicatorTone } from '@/components/shared/StatusIndicator'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { useAuth } from '@/context/AuthContext'
import { useRealtime } from '@/context/RealtimeContext'
import { cn, formatRelativeTime, formatTimestamp } from '@/lib/utils'
import { iotApi } from '@/services/api'
import type { AutomationSchedule, OperatingMode, RepellentState } from '@/types/iot'

type PendingAction =
  | { kind: 'mode'; mode: OperatingMode }
  | { kind: 'control'; state: RepellentState }

const MODE_OPTIONS: { value: OperatingMode; label: string; hint: string }[] = [
  { value: 'AUTO', label: 'AUTO', hint: 'Schedules & PIR automation' },
  { value: 'MANUAL_ON', label: 'MANUAL ON', hint: 'Force repellent active' },
  { value: 'MANUAL_OFF', label: 'MANUAL OFF', hint: 'Force repellent off' },
]

function getDeviceTone(
  esp32Online: boolean,
  backendConnected: boolean,
  repellentOn: boolean,
  hasError: boolean,
): { tone: IndicatorTone; label: string; detail: string } {
  if (hasError || !backendConnected || !esp32Online) {
    return {
      tone: 'error',
      label: !backendConnected ? 'Backend Error' : 'Device Offline',
      detail: !backendConnected
        ? 'Cannot reach FastAPI control server.'
        : 'ESP32 heartbeat timeout or offline.',
    }
  }
  if (repellentOn) {
    return {
      tone: 'active',
      label: 'Active',
      detail: 'Repellent diffuser relay is energized and running.',
    }
  }
  return {
    tone: 'inactive',
    label: 'Inactive (Standby)',
    detail: 'Device is online and waiting for schedule or manual trigger.',
  }
}

export function OverviewPage() {
  const { status, alerts, error, isLoading, applyStatusUpdate, acknowledgeAlert } = useRealtime()
  const { isAuthenticated, openLoginModal } = useAuth()

  const [pendingAction, setPendingAction] = useState<PendingAction | null>(null)
  const [isExecuting, setIsExecuting] = useState(false)
  const [ackBusyId, setAckBusyId] = useState<string | null>(null)
  const [schedules, setSchedules] = useState<AutomationSchedule[]>([])

  useEffect(() => {
    const controller = new AbortController()
    iotApi
      .listSchedules(controller.signal)
      .then((list) => setSchedules(list))
      .catch(() => {
        // Non-blocking preview on overview
      })
    return () => controller.abort()
  }, [])

  const espOnline = Boolean(status?.esp32Online)
  const backendConnected = Boolean(status?.backendConnected && !error)
  const repellentOn = status?.repellentState === 'ON'
  const deviceIndicator = getDeviceTone(
    espOnline,
    backendConnected,
    repellentOn,
    Boolean(error || status?.healthStatus === 'offline'),
  )

  const enabledSchedules = schedules.filter((s) => s.enabled)
  const activeAlerts = alerts.filter((a) => !a.acknowledged)

  async function handleAckAlert(alertId: string) {
    if (!isAuthenticated) {
      toast.info('Please sign in as Admin to acknowledge alerts.')
      openLoginModal()
      return
    }
    setAckBusyId(alertId)
    try {
      await acknowledgeAlert(alertId)
      toast.success('Alert acknowledged')
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Failed to acknowledge alert')
    } finally {
      setAckBusyId(null)
    }
  }

  function requestCommand(action: PendingAction) {
    if (!isAuthenticated) {
      toast.info('Please sign in as Admin to execute device commands.')
      openLoginModal()
      return
    }
    setPendingAction(action)
  }

  async function executeConfirmedCommand() {
    if (!pendingAction) return
    setIsExecuting(true)
    try {
      const updated =
        pendingAction.kind === 'mode'
          ? await iotApi.setOperatingMode(pendingAction.mode)
          : await iotApi.controlRepellent(pendingAction.state)

      applyStatusUpdate(updated)

      if (pendingAction.kind === 'mode') {
        toast.success(`Operating mode confirmed: ${pendingAction.mode.replace('_', ' ')}`)
      } else {
        toast.success(`Repellent command confirmed: Turned ${pendingAction.state}`)
      }
      setPendingAction(null)
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Device command failed'
      toast.error(`Command failed: ${msg}`)
    } finally {
      setIsExecuting(false)
    }
  }

  const confirmCopy =
    pendingAction?.kind === 'mode'
      ? {
          title: `Switch operating mode to ${pendingAction.mode.replace('_', ' ')}?`,
          description:
            pendingAction.mode === 'AUTO'
              ? 'ESP32 will resume automatic schedule and PIR motion control.'
              : `This will override automation and set the device to ${pendingAction.mode.replace('_', ' ')}.`,
          confirmLabel: 'Apply Mode',
          destructive: false,
        }
      : pendingAction?.kind === 'control'
        ? {
            title: `Turn Repellent ${pendingAction.state}?`,
            description:
              pendingAction.state === 'ON'
                ? 'This sends an immediate relay activation command to the ESP32 repellent unit.'
                : 'This sends an immediate relay shutdown command to stop the repellent diffuser.',
            confirmLabel: `Turn ${pendingAction.state}`,
            destructive: pendingAction.state === 'OFF',
          }
        : null

  return (
    <div className="space-y-6">
      {/* Page Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100">
              Smart Mosquito Repellent Dashboard
            </h1>
            {status?.isDemo ? <DemoBadge /> : null}
          </div>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Monitor and control your mosquito repellent device in real time.
          </p>
        </div>

        <div className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white px-4 py-2.5 shadow-xs dark:border-slate-800 dark:bg-[#111a2e]">
          <StatusIndicator
            tone={deviceIndicator.tone}
            label={deviceIndicator.label}
            pulse={deviceIndicator.tone === 'active'}
          />
          <span className="h-4 w-px bg-slate-200 dark:bg-slate-700" />
          <span className="font-mono-num text-xs text-slate-500 dark:text-slate-400">
            {status?.deviceId ?? 'ESP32-SMR-001'}
          </span>
        </div>
      </div>

      {/* Telemetry Stat Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-5">
        {/* Temperature */}
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardDescription className="font-medium">Temperature (DHT11)</CardDescription>
            <div className="rounded-lg bg-amber-50 p-2 text-amber-600 dark:bg-amber-950/50 dark:text-amber-400">
              <Thermometer className="h-4 w-4" />
            </div>
          </CardHeader>
          <CardContent>
            {isLoading && !status ? (
              <Skeleton className="h-8 w-24" />
            ) : (
              <>
                <div className="font-mono-num text-2xl font-bold tracking-tight">
                  {status?.temperatureC !== null && status?.temperatureC !== undefined
                    ? `${status.temperatureC.toFixed(1)} °C`
                    : '—'}
                </div>
                <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                  Ambient room sensor
                </p>
              </>
            )}
          </CardContent>
        </Card>

        {/* Humidity */}
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardDescription className="font-medium">Humidity</CardDescription>
            <div className="rounded-lg bg-sky-50 p-2 text-sky-600 dark:bg-sky-950/50 dark:text-sky-400">
              <Droplets className="h-4 w-4" />
            </div>
          </CardHeader>
          <CardContent>
            {isLoading && !status ? (
              <Skeleton className="h-8 w-24" />
            ) : (
              <>
                <div className="font-mono-num text-2xl font-bold tracking-tight">
                  {status?.humidityPercent !== null && status?.humidityPercent !== undefined
                    ? `${status.humidityPercent.toFixed(1)} %`
                    : '—'}
                </div>
                <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                  Relative air humidity
                </p>
              </>
            )}
          </CardContent>
        </Card>

        {/* Motion Detection */}
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardDescription className="font-medium">Motion Detection (PIR)</CardDescription>
            <div
              className={cn(
                'rounded-lg p-2',
                status?.motionDetected
                  ? 'bg-amber-50 text-amber-600 dark:bg-amber-950/50 dark:text-amber-400'
                  : 'bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400',
              )}
            >
              <Activity className="h-4 w-4" />
            </div>
          </CardHeader>
          <CardContent>
            {isLoading && !status ? (
              <Skeleton className="h-8 w-28" />
            ) : (
              <>
                <div className="flex items-center gap-2">
                  <span className="text-xl font-bold tracking-tight">
                    {status?.motionDetected ? 'Detected' : 'No Motion'}
                  </span>
                </div>
                <div className="mt-1.5">
                  <StatusIndicator
                    tone={status?.motionDetected ? 'warning' : 'inactive'}
                    label={status?.motionDetected ? 'Movement active' : 'Zone clear'}
                  />
                </div>
              </>
            )}
          </CardContent>
        </Card>

        {/* Repellent Status */}
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardDescription className="font-medium">Repellent Status</CardDescription>
            <div
              className={cn(
                'rounded-lg p-2',
                repellentOn
                  ? 'bg-emerald-50 text-emerald-600 dark:bg-emerald-950/50 dark:text-emerald-400'
                  : 'bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400',
              )}
            >
              <Flame className="h-4 w-4" />
            </div>
          </CardHeader>
          <CardContent>
            {isLoading && !status ? (
              <Skeleton className="h-8 w-20" />
            ) : (
              <>
                <div className="flex items-center gap-2.5">
                  <span
                    className={cn(
                      'font-mono-num text-2xl font-bold tracking-tight',
                      repellentOn
                        ? 'text-emerald-600 dark:text-emerald-400'
                        : 'text-slate-600 dark:text-slate-400',
                    )}
                  >
                    {status?.repellentState ?? 'OFF'}
                  </span>
                  <Badge variant={repellentOn ? 'default' : 'secondary'}>
                    {status?.operatingMode.replace('_', ' ') ?? 'AUTO'}
                  </Badge>
                </div>
                <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                  Relay actuator output
                </p>
              </>
            )}
          </CardContent>
        </Card>

        {/* Device Connectivity */}
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardDescription className="font-medium">Device Connectivity</CardDescription>
            <div
              className={cn(
                'rounded-lg p-2',
                espOnline
                  ? 'bg-emerald-50 text-emerald-600 dark:bg-emerald-950/50 dark:text-emerald-400'
                  : 'bg-red-50 text-red-600 dark:bg-red-950/50 dark:text-red-400',
              )}
            >
              {espOnline ? <Wifi className="h-4 w-4" /> : <WifiOff className="h-4 w-4" />}
            </div>
          </CardHeader>
          <CardContent>
            {isLoading && !status ? (
              <Skeleton className="h-8 w-24" />
            ) : (
              <>
                <div className="text-xl font-bold tracking-tight">
                  {espOnline ? 'Online' : 'Offline'}
                </div>
                <div className="mt-1.5">
                  <StatusIndicator
                    tone={espOnline ? 'active' : 'error'}
                    label={`Sync ${formatRelativeTime(status?.lastDataReceivedAt)}`}
                    pulse={espOnline}
                  />
                </div>
              </>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Live System Alerts */}
      {activeAlerts.length > 0 ? (
        <Card className="border-amber-200/90 bg-amber-50/40 dark:border-amber-900/60 dark:bg-amber-950/20">
          <CardHeader className="pb-3">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Bell className="h-4 w-4 text-amber-600 dark:text-amber-400" />
                <CardTitle className="text-sm">
                  Active Real-Time Alerts ({activeAlerts.length})
                </CardTitle>
              </div>
              <Link
                to="/environment"
                className="text-xs font-medium text-emerald-700 hover:underline dark:text-emerald-400"
              >
                View Analytics
              </Link>
            </div>
          </CardHeader>
          <CardContent className="space-y-2.5">
            {activeAlerts.map((alert) => (
              <div
                key={alert.id}
                className="flex flex-col gap-3 rounded-lg border border-amber-200/80 bg-white px-4 py-3 sm:flex-row sm:items-center sm:justify-between dark:border-amber-900/50 dark:bg-slate-900/70"
              >
                <div className="space-y-0.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant={alert.severity === 'critical' ? 'destructive' : 'warning'}>
                      {alert.severity.toUpperCase()}
                    </Badge>
                    <span className="text-sm font-semibold">{alert.title}</span>
                    <span className="font-mono-num text-[11px] text-slate-400">
                      {formatRelativeTime(alert.triggeredAt)}
                    </span>
                  </div>
                  <p className="text-xs text-slate-600 dark:text-slate-300">{alert.message}</p>
                </div>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={ackBusyId === alert.id}
                  onClick={() => void handleAckAlert(alert.id)}
                >
                  <Check className="h-3.5 w-3.5" />
                  {ackBusyId === alert.id ? 'Saving...' : 'Acknowledge'}
                </Button>
              </div>
            ))}
          </CardContent>
        </Card>
      ) : null}

      {/* Control & Status Grid */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Device Control Panel */}
        <Card className="lg:col-span-2">
          <CardHeader className="border-b border-slate-100 pb-4 dark:border-slate-800">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <CardTitle>Device Control</CardTitle>
                <CardDescription className="mt-1">
                  Send verified operating mode and relay commands to the ESP32 unit.
                </CardDescription>
              </div>
              {!isAuthenticated ? (
                <Button variant="outline" size="sm" onClick={openLoginModal}>
                  <Lock className="h-3.5 w-3.5" />
                  Unlock Controls
                </Button>
              ) : (
                <Badge variant="default">Admin Authorized</Badge>
              )}
            </div>
          </CardHeader>

          <CardContent className="space-y-6 pt-5">
            {/* Operating Mode Segmented Control */}
            <div className="space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="text-sm font-semibold text-slate-800 dark:text-slate-200">
                  Operating Mode
                </span>
                <span className="text-xs text-slate-500 dark:text-slate-400">
                  Current:{' '}
                  <strong className="text-slate-800 dark:text-slate-200">
                    {status?.operatingMode.replace('_', ' ') ?? '—'}
                  </strong>
                </span>
              </div>

              <div
                className="grid grid-cols-1 gap-2 rounded-xl bg-slate-100 p-1.5 sm:grid-cols-3 dark:bg-slate-900"
                role="group"
                aria-label="Operating Mode"
              >
                {MODE_OPTIONS.map((option) => {
                  const active = status?.operatingMode === option.value
                  return (
                    <button
                      key={option.value}
                      type="button"
                      disabled={isExecuting || !backendConnected}
                      onClick={() => requestCommand({ kind: 'mode', mode: option.value })}
                      className={cn(
                        'flex flex-col items-start rounded-lg px-3.5 py-2.5 text-left transition-all cursor-pointer disabled:cursor-not-allowed disabled:opacity-50',
                        active
                          ? 'bg-white text-emerald-700 shadow-xs ring-1 ring-emerald-500/30 dark:bg-[#18233c] dark:text-emerald-300'
                          : 'text-slate-600 hover:bg-white/60 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800/60 dark:hover:text-slate-100',
                      )}
                    >
                      <span className="text-xs font-bold tracking-wide">{option.label}</span>
                      <span className="mt-0.5 text-[11px] opacity-80">{option.hint}</span>
                    </button>
                  )
                })}
              </div>
            </div>

            {/* Direct Repellent ON / OFF Actions */}
            <div className="space-y-2.5">
              <span className="text-sm font-semibold text-slate-800 dark:text-slate-200">
                Manual Relay Override
              </span>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <Button
                  size="lg"
                  disabled={isExecuting || !backendConnected}
                  onClick={() => requestCommand({ kind: 'control', state: 'ON' })}
                  className="h-12 justify-center text-sm font-semibold"
                >
                  <Power className="h-4 w-4" />
                  Turn ON
                </Button>
                <Button
                  size="lg"
                  variant="destructive"
                  disabled={isExecuting || !backendConnected}
                  onClick={() => requestCommand({ kind: 'control', state: 'OFF' })}
                  className="h-12 justify-center text-sm font-semibold"
                >
                  <PowerOff className="h-4 w-4" />
                  Turn OFF
                </Button>
              </div>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Commands require confirmation and wait for FastAPI + ESP32 acknowledgement before
                updating status.
              </p>
            </div>
          </CardContent>
        </Card>

        {/* System Health & Schedule Snapshot */}
        <Card className="flex flex-col justify-between">
          <CardHeader className="border-b border-slate-100 pb-4 dark:border-slate-800">
            <CardTitle>Device Status & Automation</CardTitle>
            <CardDescription>Live health indicator and active firmware cycles</CardDescription>
          </CardHeader>
          <CardContent className="space-y-5 pt-5">
            {/* Three-State Status Legend */}
            <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-900/50">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                  Live Indicator
                </span>
                <StatusIndicator
                  tone={deviceIndicator.tone}
                  label={deviceIndicator.label}
                  pulse={deviceIndicator.tone === 'active'}
                />
              </div>
              <p className="mt-2 text-xs text-slate-600 dark:text-slate-400">
                {deviceIndicator.detail}
              </p>

              <div className="mt-3 grid grid-cols-3 gap-2 border-t border-slate-200/80 pt-3 text-[11px] dark:border-slate-800">
                <StatusIndicator tone="active" label="Active" />
                <StatusIndicator tone="inactive" label="Inactive" />
                <StatusIndicator tone="error" label="Error/Offline" />
              </div>
            </div>

            {/* Active Schedules Summary */}
            <div className="space-y-2.5">
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                  <CalendarClock className="h-3.5 w-3.5" />
                  Active Schedules ({enabledSchedules.length})
                </span>
                <Link
                  to="/schedules"
                  className="text-xs font-medium text-emerald-600 hover:underline dark:text-emerald-400"
                >
                  Manage
                </Link>
              </div>

              {enabledSchedules.length > 0 ? (
                <div className="space-y-2">
                  {enabledSchedules.slice(0, 3).map((sched) => (
                    <div
                      key={sched.id}
                      className="flex items-center justify-between rounded-lg border border-slate-200/80 px-3 py-2 text-xs dark:border-slate-800"
                    >
                      <span className="font-medium text-slate-700 dark:text-slate-300">
                        {sched.label}
                      </span>
                      <span className="font-mono-num font-semibold text-emerald-700 dark:text-emerald-400">
                        {sched.startTime}–{sched.endTime}
                      </span>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  No active schedules configured.
                </p>
              )}
            </div>

            <div className="flex items-center justify-between border-t border-slate-100 pt-3 text-xs text-slate-500 dark:border-slate-800 dark:text-slate-400">
              <span className="inline-flex items-center gap-1.5">
                <Radio className="h-3.5 w-3.5" />
                Last telemetry
              </span>
              <span className="font-mono-num">{formatTimestamp(status?.lastDataReceivedAt)}</span>
            </div>

            {status?.errorMessage ? (
              <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800 dark:border-amber-900/60 dark:bg-amber-950/50 dark:text-amber-300">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{status.errorMessage}</span>
              </div>
            ) : null}
          </CardContent>
        </Card>
      </div>

      {confirmCopy ? (
        <ConfirmActionDialog
          open={pendingAction !== null}
          onOpenChange={(open) => {
            if (!open && !isExecuting) setPendingAction(null)
          }}
          title={confirmCopy.title}
          description={confirmCopy.description}
          confirmLabel={confirmCopy.confirmLabel}
          destructive={confirmCopy.destructive}
          isPending={isExecuting}
          onConfirm={() => void executeConfirmedCommand()}
        />
      ) : null}
    </div>
  )
}

