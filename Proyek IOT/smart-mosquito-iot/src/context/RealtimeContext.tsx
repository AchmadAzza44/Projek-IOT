import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from 'react'
import { toast } from 'sonner'
import { env } from '@/config/env'
import { usePolling } from '@/hooks/usePolling'
import { iotApi } from '@/services/api'
import {
  ApiError,
  getUseMockApiPreference,
  setUseMockApiPreference,
} from '@/services/api/httpClient'
import type { SystemAlert, SystemStatus, TransportMode } from '@/types/iot'

const POLLING_STORAGE_KEY = 'smr_polling_interval_ms'

export interface RealtimeTransportAdapter {
  mode: TransportMode
  supportsPush: boolean
  description: string
}

interface RealtimeContextValue {
  status: SystemStatus | null
  alerts: SystemAlert[]
  unacknowledgedAlertCount: number
  error: ApiError | null
  isLoading: boolean
  isRefreshing: boolean
  lastUpdatedAt: string | null
  useMockMode: boolean
  setUseMockMode: (enabled: boolean) => void
  pollingIntervalMs: number
  setPollingIntervalMs: (ms: number) => void
  wsConnected: boolean
  transport: RealtimeTransportAdapter
  refreshStatus: () => Promise<void>
  applyStatusUpdate: (nextStatus: SystemStatus) => void
  acknowledgeAlert: (alertId: string) => Promise<void>
}

const RealtimeContext = createContext<RealtimeContextValue | undefined>(undefined)

function getInitialPollingInterval(): number {
  try {
    const saved = localStorage.getItem(POLLING_STORAGE_KEY)
    if (saved) {
      const parsed = Number.parseInt(saved, 10)
      if (Number.isFinite(parsed) && parsed >= 1500 && parsed <= 30000) {
        return parsed
      }
    }
  } catch {
    // Ignore storage issues
  }
  return env.defaultPollingIntervalMs
}

export function RealtimeProvider({ children }: { children: ReactNode }) {
  const [useMockMode, setUseMockModeState] = useState<boolean>(getUseMockApiPreference)
  const [pollingIntervalMs, setPollingIntervalState] = useState<number>(
    getInitialPollingInterval,
  )
  const [wsConnected, setWsConnected] = useState(false)
  const [wsStatus, setWsStatus] = useState<SystemStatus | null>(null)
  const [wsLastUpdatedAt, setWsLastUpdatedAt] = useState<string | null>(null)
  const [alerts, setAlerts] = useState<SystemAlert[]>([])
  const seenAlertIdsRef = useRef<Set<string>>(new Set())

  const mergeAlerts = useCallback((incoming: SystemAlert[], notifyNew: boolean) => {
    setAlerts(incoming)
    if (notifyNew) {
      for (const alert of incoming) {
        if (!alert.acknowledged && !seenAlertIdsRef.current.has(alert.id)) {
          seenAlertIdsRef.current.add(alert.id)
          if (alert.severity === 'critical') {
            toast.error(`${alert.title}: ${alert.message}`)
          } else {
            toast.warning(`${alert.title}: ${alert.message}`)
          }
        }
      }
    } else {
      for (const alert of incoming) {
        seenAlertIdsRef.current.add(alert.id)
      }
    }
  }, [])

  // WebSocket stream when connected to Live FastAPI backend
  useEffect(() => {
    if (useMockMode) {
      setWsConnected(false)
      setWsStatus(null)
      return
    }

    let closedByUser = false
    let socket: WebSocket | null = null
    let reconnectTimer: number | undefined

    const connect = () => {
      if (closedByUser) return
      try {
        socket = new WebSocket(env.wsStatusUrl)
      } catch {
        setWsConnected(false)
        reconnectTimer = window.setTimeout(connect, 5000)
        return
      }

      socket.onopen = () => {
        setWsConnected(true)
      }

      socket.onmessage = (event) => {
        try {
          const payload = JSON.parse(event.data as string) as {
            type?: string
            status?: SystemStatus
            alerts?: SystemAlert[]
          }
          if (payload.type === 'snapshot' && payload.status) {
            setWsStatus({ ...payload.status, isDemo: false })
            setWsLastUpdatedAt(new Date().toISOString())
          }
          if (Array.isArray(payload.alerts)) {
            mergeAlerts(payload.alerts, seenAlertIdsRef.current.size > 0)
          }
        } catch {
          // Ignore malformed frame
        }
      }

      socket.onerror = () => {
        setWsConnected(false)
      }

      socket.onclose = () => {
        setWsConnected(false)
        if (!closedByUser) {
          reconnectTimer = window.setTimeout(connect, 5000)
        }
      }
    }

    connect()

    return () => {
      closedByUser = true
      if (reconnectTimer) window.clearTimeout(reconnectTimer)
      socket?.close()
      setWsConnected(false)
    }
  }, [useMockMode, mergeAlerts])

  // REST polling fallback (active in Demo Mode or when WebSocket is disconnected)
  const pollEnabled = useMockMode || !wsConnected

  const fetcher = useCallback(async (signal: AbortSignal) => {
    const [nextStatus, nextAlerts] = await Promise.all([
      iotApi.getStatus(signal),
      iotApi.listAlerts(signal).catch(() => [] as SystemAlert[]),
    ])
    mergeAlerts(nextAlerts, false)
    return nextStatus
  }, [mergeAlerts])

  const {
    data: polledStatus,
    error,
    isLoading,
    isRefreshing,
    lastUpdatedAt: polledUpdatedAt,
    refetch,
    setData: setPolledData,
  } = usePolling<SystemStatus>({
    fetcher,
    intervalMs: pollingIntervalMs,
    enabled: pollEnabled,
  })

  const setUseMockMode = useCallback(
    (enabled: boolean) => {
      setUseMockApiPreference(enabled)
      setUseMockModeState(enabled)
      seenAlertIdsRef.current.clear()
      void refetch()
    },
    [refetch],
  )

  const setPollingIntervalMs = useCallback((ms: number) => {
    const clamped = Math.min(30000, Math.max(1500, ms))
    setPollingIntervalState(clamped)
    try {
      localStorage.setItem(POLLING_STORAGE_KEY, String(clamped))
    } catch {
      // Ignore storage issues
    }
  }, [])

  const applyStatusUpdate = useCallback(
    (nextStatus: SystemStatus) => {
      if (wsConnected) {
        setWsStatus(nextStatus)
      } else {
        setPolledData(nextStatus)
      }
    },
    [wsConnected, setPolledData],
  )

  const acknowledgeAlert = useCallback(async (alertId: string) => {
    const updated = await iotApi.acknowledgeAlert(alertId)
    setAlerts((prev) => prev.map((a) => (a.id === updated.id ? updated : a)))
  }, [])

  const activeStatus = !useMockMode && wsConnected && wsStatus ? wsStatus : polledStatus
  const activeUpdatedAt =
    !useMockMode && wsConnected && wsLastUpdatedAt ? wsLastUpdatedAt : polledUpdatedAt

  const transport: RealtimeTransportAdapter =
    !useMockMode && wsConnected
      ? {
          mode: 'websocket',
          supportsPush: true,
          description: 'WebSocket Live Stream (REST Polling fallback active)',
        }
      : {
          mode: 'polling',
          supportsPush: false,
          description: useMockMode
            ? 'Demo Mode REST Simulator'
            : 'HTTP REST Polling (WebSocket reconnecting)',
        }

  const unacknowledgedAlertCount = alerts.filter((a) => !a.acknowledged).length

  return (
    <RealtimeContext.Provider
      value={{
        status: activeStatus,
        alerts,
        unacknowledgedAlertCount,
        error: wsConnected ? null : error,
        isLoading: wsConnected && wsStatus ? false : isLoading,
        isRefreshing,
        lastUpdatedAt: activeUpdatedAt,
        useMockMode,
        setUseMockMode,
        pollingIntervalMs,
        setPollingIntervalMs,
        wsConnected,
        transport,
        refreshStatus: refetch,
        applyStatusUpdate,
        acknowledgeAlert,
      }}
    >
      {children}
    </RealtimeContext.Provider>
  )
}

export function useRealtime(): RealtimeContextValue {
  const ctx = useContext(RealtimeContext)
  if (!ctx) throw new Error('useRealtime must be used within RealtimeProvider')
  return ctx
}
