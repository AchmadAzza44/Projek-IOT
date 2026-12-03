import { useCallback } from 'react'
import {
  Activity,
  CheckCircle2,
  Clock,
  Cpu,
  Globe,
  HardDrive,
  RefreshCw,
  ShieldAlert,
  Signal,
  Wifi,
} from 'lucide-react'
import { DemoBadge } from '@/components/shared/DemoBadge'
import { StatusIndicator } from '@/components/shared/StatusIndicator'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { useRealtime } from '@/context/RealtimeContext'
import { usePolling } from '@/hooks/usePolling'
import { formatRelativeTime, formatTimestamp, formatUptime } from '@/lib/utils'
import { iotApi } from '@/services/api'
import type { DeviceInfo } from '@/types/iot'

function getSignalQuality(rssi: number): { label: string; tone: 'active' | 'warning' | 'error' } {
  if (rssi >= -60) return { label: 'Excellent', tone: 'active' }
  if (rssi >= -72) return { label: 'Good', tone: 'active' }
  if (rssi >= -82) return { label: 'Fair', tone: 'warning' }
  return { label: 'Weak', tone: 'error' }
}

function getSubsystemBadge(state: 'ok' | 'warning' | 'error') {
  if (state === 'ok') return <Badge variant="default">Healthy</Badge>
  if (state === 'warning') return <Badge variant="warning">Warning</Badge>
  return <Badge variant="destructive">Fault</Badge>
}

export function DeviceMonitoringPage() {
  const { pollingIntervalMs, status } = useRealtime()

  const fetcher = useCallback((signal: AbortSignal) => iotApi.getDeviceInfo(signal), [])
  const { data: device, error, isLoading, isRefreshing, refetch } = usePolling<DeviceInfo>({
    fetcher,
    intervalMs: Math.max(pollingIntervalMs, 4000),
  })

  const isOnline = Boolean(device?.wifiConnected && status?.esp32Online !== false && !error)
  const signal = getSignalQuality(device?.wifiSignalRssi ?? -90)

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100">
              Device Monitoring
            </h1>
            {device?.isDemo ? <DemoBadge /> : null}
          </div>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Hardware telemetry, network diagnostics, and microcontroller health checks.
          </p>
        </div>

        <Button variant="outline" size="sm" onClick={() => void refetch()} disabled={isRefreshing}>
          <RefreshCw className={`h-4 w-4 ${isRefreshing ? 'animate-spin' : ''}`} />
          Refresh Diagnostics
        </Button>
      </div>

      {error ? (
        <Card className="border-red-200 dark:border-red-900/60">
          <CardContent className="flex items-center gap-3 p-5 text-sm text-red-700 dark:text-red-300">
            <ShieldAlert className="h-5 w-5 shrink-0" />
            <span>Failed to load ESP32 device diagnostics: {error.message}</span>
          </CardContent>
        </Card>
      ) : null}

      {/* Device Health Banner */}
      <Card>
        <CardContent className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-4">
            <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-emerald-50 text-emerald-600 dark:bg-emerald-950/60 dark:text-emerald-400">
              <Cpu className="h-6 w-6" />
            </div>
            <div>
              <div className="flex items-center gap-2.5">
                <h2 className="text-lg font-semibold">
                  {device?.deviceName ?? 'Smart Mosquito Repellent'}
                </h2>
                <StatusIndicator
                  tone={isOnline ? 'active' : 'error'}
                  label={isOnline ? 'Online & Healthy' : 'Offline / Unreachable'}
                  pulse={isOnline}
                />
              </div>
              <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                Board: {device?.board ?? 'ESP32 DevKit V1'} • Device ID:{' '}
                <span className="font-mono-num">{device?.deviceId ?? '—'}</span>
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-4 text-xs">
            <div className="rounded-lg border border-slate-200 px-3 py-2 dark:border-slate-800">
              <span className="block text-slate-500 dark:text-slate-400">Last Communication</span>
              <span className="font-mono-num font-semibold">
                {device
                  ? `${formatTimestamp(device.lastCommunicationAt)} (${formatRelativeTime(device.lastCommunicationAt)})`
                  : '—'}
              </span>
            </div>
            <div className="rounded-lg border border-slate-200 px-3 py-2 dark:border-slate-800">
              <span className="block text-slate-500 dark:text-slate-400">Heartbeat Latency</span>
              <span className="font-mono-num font-semibold text-emerald-600 dark:text-emerald-400">
                {device ? `${device.communicationLatencyMs} ms` : '—'}
              </span>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Hardware & Network Specs */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Hardware & Firmware Specifications</CardTitle>
            <CardDescription>Identity and runtime telemetry reported by ESP32</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {isLoading && !device ? (
              <div className="space-y-2.5">
                <Skeleton className="h-9 w-full" />
                <Skeleton className="h-9 w-full" />
                <Skeleton className="h-9 w-full" />
                <Skeleton className="h-9 w-full" />
              </div>
            ) : (
              <dl className="divide-y divide-slate-100 text-sm dark:divide-slate-800">
                <div className="flex items-center justify-between py-2.5">
                  <dt className="text-slate-500 dark:text-slate-400">Device Name</dt>
                  <dd className="font-medium">{device?.deviceName ?? 'Smart Mosquito Repellent'}</dd>
                </div>
                <div className="flex items-center justify-between py-2.5">
                  <dt className="text-slate-500 dark:text-slate-400">Device ID</dt>
                  <dd className="font-mono-num font-medium">{device?.deviceId ?? '—'}</dd>
                </div>
                <div className="flex items-center justify-between py-2.5">
                  <dt className="text-slate-500 dark:text-slate-400">Board</dt>
                  <dd className="font-medium">{device?.board ?? 'ESP32 DevKit V1'}</dd>
                </div>
                <div className="flex items-center justify-between py-2.5">
                  <dt className="text-slate-500 dark:text-slate-400">Firmware Version</dt>
                  <dd className="font-mono-num font-medium">{device?.firmwareVersion ?? '—'}</dd>
                </div>
                <div className="flex items-center justify-between py-2.5">
                  <dt className="inline-flex items-center gap-1.5 text-slate-500 dark:text-slate-400">
                    <Clock className="h-3.5 w-3.5" />
                    Uptime
                  </dt>
                  <dd className="font-mono-num font-semibold text-emerald-700 dark:text-emerald-400">
                    {device ? formatUptime(device.uptimeSeconds) : '—'}
                  </dd>
                </div>
                <div className="flex items-center justify-between py-2.5">
                  <dt className="inline-flex items-center gap-1.5 text-slate-500 dark:text-slate-400">
                    <HardDrive className="h-3.5 w-3.5" />
                    Free Heap Memory
                  </dt>
                  <dd className="font-mono-num font-medium">
                    {device ? `${(device.freeHeapBytes / 1024).toFixed(1)} KB` : '—'}
                  </dd>
                </div>
              </dl>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Network & Subsystem Health</CardTitle>
            <CardDescription>
              Wi-Fi link status and peripheral diagnostics (credentials are never stored on client)
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-5">
            {isLoading && !device ? (
              <div className="space-y-2.5">
                <Skeleton className="h-9 w-full" />
                <Skeleton className="h-9 w-full" />
                <Skeleton className="h-24 w-full" />
              </div>
            ) : (
              <>
                <dl className="divide-y divide-slate-100 text-sm dark:divide-slate-800">
                  <div className="flex items-center justify-between py-2.5">
                    <dt className="inline-flex items-center gap-1.5 text-slate-500 dark:text-slate-400">
                      <Wifi className="h-3.5 w-3.5" />
                      Wi-Fi Connection
                    </dt>
                    <dd className="flex items-center gap-2 font-medium">
                      <span>{device?.wifiSsid ?? '—'}</span>
                      <Badge variant={device?.wifiConnected ? 'default' : 'destructive'}>
                        {device?.wifiConnected ? 'Connected' : 'Disconnected'}
                      </Badge>
                    </dd>
                  </div>
                  <div className="flex items-center justify-between py-2.5">
                    <dt className="inline-flex items-center gap-1.5 text-slate-500 dark:text-slate-400">
                      <Signal className="h-3.5 w-3.5" />
                      Signal Strength (RSSI)
                    </dt>
                    <dd className="flex items-center gap-2 font-mono-num font-medium">
                      <span>{device ? `${device.wifiSignalRssi} dBm` : '—'}</span>
                      <StatusIndicator tone={signal.tone} label={signal.label} />
                    </dd>
                  </div>
                  <div className="flex items-center justify-between py-2.5">
                    <dt className="inline-flex items-center gap-1.5 text-slate-500 dark:text-slate-400">
                      <Globe className="h-3.5 w-3.5" />
                      IP Address
                    </dt>
                    <dd className="font-mono-num font-medium">{device?.ipAddress ?? '—'}</dd>
                  </div>
                  <div className="flex items-center justify-between py-2.5">
                    <dt className="text-slate-500 dark:text-slate-400">MAC Address</dt>
                    <dd className="font-mono-num text-xs font-medium">{device?.macAddress ?? '—'}</dd>
                  </div>
                </dl>

                <div className="rounded-xl border border-slate-200/80 bg-slate-50/70 p-4 dark:border-slate-800 dark:bg-slate-900/50">
                  <p className="mb-3 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    <Activity className="h-3.5 w-3.5" />
                    Peripheral Health Checks
                  </p>
                  <div className="grid grid-cols-2 gap-3 text-xs">
                    <div className="flex items-center justify-between rounded-lg bg-white px-3 py-2 dark:bg-slate-900">
                      <span className="inline-flex items-center gap-1.5 font-medium">
                        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
                        DHT11 Sensor
                      </span>
                      {getSubsystemBadge(device?.healthChecks.dht11Sensor ?? 'ok')}
                    </div>
                    <div className="flex items-center justify-between rounded-lg bg-white px-3 py-2 dark:bg-slate-900">
                      <span className="inline-flex items-center gap-1.5 font-medium">
                        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
                        PIR Motion
                      </span>
                      {getSubsystemBadge(device?.healthChecks.pirSensor ?? 'ok')}
                    </div>
                    <div className="flex items-center justify-between rounded-lg bg-white px-3 py-2 dark:bg-slate-900">
                      <span className="inline-flex items-center gap-1.5 font-medium">
                        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
                        Relay Module
                      </span>
                      {getSubsystemBadge(device?.healthChecks.relayModule ?? 'ok')}
                    </div>
                    <div className="flex items-center justify-between rounded-lg bg-white px-3 py-2 dark:bg-slate-900">
                      <span className="inline-flex items-center gap-1.5 font-medium">
                        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
                        NTP Time Sync
                      </span>
                      {getSubsystemBadge(device?.healthChecks.ntpSync ?? 'ok')}
                    </div>
                  </div>
                </div>
              </>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  )
}

