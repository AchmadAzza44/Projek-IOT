import type {
  ActivityLog,
  ActivityPageResponse,
  ActivityQueryParams,
  ActivityType,
  AnalyticsSummary,
  AutomationSchedule,
  DeviceInfo,
  HourlyMotionBucket,
  LatestSensorReading,
  LoginCredentials,
  LoginResponse,
  OperatingMode,
  RepellentState,
  SchedulePayload,
  SensorHistoryPoint,
  SensorHistoryResponse,
  SensorRange,
  SystemAlert,
  SystemStatus,
} from '@/types/iot'
import { ApiError, setStoredAuthToken } from '@/services/api/httpClient'

const STORAGE_KEY_SCHEDULES = 'smr_demo_schedules_v1'
const STORAGE_KEY_ACTIVITY = 'smr_demo_activity_v1'
const STORAGE_KEY_CONTROL = 'smr_demo_control_v1'

const DEFAULT_SCHEDULES: AutomationSchedule[] = [
  {
    id: 'sched-evening-1',
    label: 'Evening Dusk Cycle',
    startTime: '18:00',
    endTime: '18:30',
    enabled: true,
    syncedWithEsp32: true,
    updatedAt: new Date(Date.now() - 3600_000 * 12).toISOString(),
  },
  {
    id: 'sched-evening-2',
    label: 'Night Protection Cycle',
    startTime: '20:00',
    endTime: '20:30',
    enabled: true,
    syncedWithEsp32: true,
    updatedAt: new Date(Date.now() - 3600_000 * 12).toISOString(),
  },
]

function buildInitialActivities(): ActivityLog[] {
  const now = Date.now()
  return [
    {
      id: 'act-1',
      timestamp: new Date(now - 90_000).toISOString(),
      activity: 'Motion Detected',
      deviceMode: 'AUTO',
      repellentStatus: 'ON',
      pirDetected: true,
      description: 'PIR sensor triggered in living zone while AUTO schedule active.',
    },
    {
      id: 'act-2',
      timestamp: new Date(now - 10 * 60_000).toISOString(),
      activity: 'Repellent Turned ON',
      deviceMode: 'AUTO',
      repellentStatus: 'ON',
      pirDetected: true,
      description: 'Relay energized automatically via AUTO policy.',
    },
    {
      id: 'act-3',
      timestamp: new Date(now - 42 * 60_000).toISOString(),
      activity: 'Operating Mode Changed',
      deviceMode: 'AUTO',
      repellentStatus: 'OFF',
      pirDetected: false,
      description: 'Operating mode updated to AUTO by admin.',
    },
    {
      id: 'act-4',
      timestamp: new Date(now - 2 * 3600_000).toISOString(),
      activity: 'Repellent Turned OFF',
      deviceMode: 'MANUAL_OFF',
      repellentStatus: 'OFF',
      pirDetected: false,
      description: 'Repellent relay turned OFF manually.',
    },
    {
      id: 'act-5',
      timestamp: new Date(now - 5 * 3600_000).toISOString(),
      activity: 'Schedule Triggered',
      deviceMode: 'AUTO',
      repellentStatus: 'ON',
      pirDetected: false,
      description: 'Evening Dusk Cycle (18:00–18:30) executed on ESP32.',
    },
    {
      id: 'act-6',
      timestamp: new Date(now - 9 * 3600_000).toISOString(),
      activity: 'Device Connected',
      deviceMode: 'AUTO',
      repellentStatus: 'OFF',
      pirDetected: false,
      description: 'ESP32-SMR-001 established MQTT/HTTP heartbeat with FastAPI.',
    },
    {
      id: 'act-7',
      timestamp: new Date(now - 9.2 * 3600_000).toISOString(),
      activity: 'Device Disconnected',
      deviceMode: 'AUTO',
      repellentStatus: 'OFF',
      pirDetected: false,
      description: 'Temporary Wi-Fi router lease renewal; device reconnected cleanly.',
    },
    {
      id: 'act-8',
      timestamp: new Date(now - 24 * 3600_000).toISOString(),
      activity: 'Schedule Updated',
      deviceMode: 'AUTO',
      repellentStatus: 'OFF',
      pirDetected: false,
      description: 'Night Protection Cycle (20:00–20:30) synced to ESP32 NVS.',
    },
  ]
}

interface PersistedControlState {
  operatingMode: OperatingMode
  repellentState: RepellentState
  esp32Online: boolean
}

function loadSchedules(): AutomationSchedule[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY_SCHEDULES)
    if (raw) {
      const parsed = JSON.parse(raw) as AutomationSchedule[]
      if (Array.isArray(parsed) && parsed.length > 0) return parsed
    }
  } catch {
    // Ignore storage issues
  }
  return DEFAULT_SCHEDULES
}

function saveSchedules(list: AutomationSchedule[]): void {
  try {
    localStorage.setItem(STORAGE_KEY_SCHEDULES, JSON.stringify(list))
  } catch {
    // Ignore storage issues
  }
}

function loadActivities(): ActivityLog[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY_ACTIVITY)
    if (raw) {
      const parsed = JSON.parse(raw) as ActivityLog[]
      if (Array.isArray(parsed)) return parsed
    }
  } catch {
    // Ignore storage issues
  }
  return buildInitialActivities()
}

function saveActivities(list: ActivityLog[]): void {
  try {
    localStorage.setItem(STORAGE_KEY_ACTIVITY, JSON.stringify(list.slice(0, 120)))
  } catch {
    // Ignore storage issues
  }
}

function loadControlState(): PersistedControlState {
  try {
    const raw = localStorage.getItem(STORAGE_KEY_CONTROL)
    if (raw) {
      const parsed = JSON.parse(raw) as PersistedControlState
      if (parsed && parsed.operatingMode && parsed.repellentState) return parsed
    }
  } catch {
    // Ignore storage issues
  }
  return {
    operatingMode: 'AUTO',
    repellentState: 'ON',
    esp32Online: true,
  }
}

function saveControlState(state: PersistedControlState): void {
  try {
    localStorage.setItem(STORAGE_KEY_CONTROL, JSON.stringify(state))
  } catch {
    // Ignore storage issues
  }
}

let schedulesStore: AutomationSchedule[] = loadSchedules()
let activitiesStore: ActivityLog[] = loadActivities()
let controlStore: PersistedControlState = loadControlState()
let alertsStore: SystemAlert[] = [
  {
    id: 'alt-demo-1',
    severity: 'warning',
    category: 'HUMIDITY',
    title: 'Elevated Evening Humidity (Demo)',
    message:
      'Ambient humidity reached 74.2% — favorable mosquito breeding/activity conditions detected.',
    triggeredAt: new Date(Date.now() - 8 * 60_000).toISOString(),
    acknowledged: false,
  },
  {
    id: 'alt-demo-2',
    severity: 'info',
    category: 'MOTION',
    title: 'Frequent Dusk PIR Motion (Demo)',
    message: '14 motion events recorded near 18:00–20:00 peak window.',
    triggeredAt: new Date(Date.now() - 45 * 60_000).toISOString(),
    acknowledged: true,
    acknowledgedAt: new Date(Date.now() - 30 * 60_000).toISOString(),
    acknowledgedBy: 'admin',
  },
]
const bootTimestamp = Date.now() - (4 * 86400 + 7 * 3600 + 23 * 60) * 1000
let simulatedMotionHoldUntil = 0

function delay(ms: number, signal?: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) {
      reject(new ApiError('Request canceled', { isCanceled: true }))
      return
    }
    const timer = window.setTimeout(() => {
      signal?.removeEventListener('abort', onAbort)
      resolve()
    }, ms)
    function onAbort() {
      window.clearTimeout(timer)
      reject(new ApiError('Request canceled', { isCanceled: true }))
    }
    signal?.addEventListener('abort', onAbort, { once: true })
  })
}

function computeDemoSensors() {
  const t = Date.now() / 1000
  const temperatureC = Number((28.4 + Math.sin(t / 45) * 0.9 + Math.cos(t / 17) * 0.3).toFixed(1))
  const humidityPercent = Number((68.5 + Math.cos(t / 60) * 4.2 + Math.sin(t / 23) * 1.1).toFixed(1))

  if (Date.now() > simulatedMotionHoldUntil && Math.sin(t / 13) > 0.85) {
    simulatedMotionHoldUntil = Date.now() + 9000
  }
  const motionDetected = Date.now() < simulatedMotionHoldUntil

  return { temperatureC, humidityPercent, motionDetected }
}

function appendActivity(
  activity: ActivityType,
  description: string,
  pirDetected: boolean,
): void {
  const entry: ActivityLog = {
    id: `act-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
    timestamp: new Date().toISOString(),
    activity,
    deviceMode: controlStore.operatingMode,
    repellentStatus: controlStore.repellentState,
    pirDetected,
    description,
  }
  activitiesStore = [entry, ...activitiesStore]
  saveActivities(activitiesStore)
}

function generateHistoryPoints(range: SensorRange): SensorHistoryPoint[] {
  const now = Date.now()
  const points: SensorHistoryPoint[] = []

  const config =
    range === 'day'
      ? { count: 24, stepMs: 3600_000 }
      : range === 'week'
        ? { count: 28, stepMs: 6 * 3600_000 }
        : { count: 30, stepMs: 24 * 3600_000 }

  for (let i = config.count - 1; i >= 0; i--) {
    const ts = new Date(now - i * config.stepMs)
    const phase = i * 0.45
    const temp = Number((28.2 + Math.sin(phase) * 1.8 + Math.cos(phase * 0.5) * 0.7).toFixed(1))
    const hum = Number((69.0 + Math.cos(phase) * 6.5 - Math.sin(phase * 0.4) * 2.1).toFixed(1))
    const motionCount = Math.max(
      0,
      Math.round(3 + Math.sin(phase * 1.3) * 3 + (i % 5 === 0 ? 4 : 0)),
    )

    const label =
      range === 'day'
        ? ts.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', hour12: false })
        : ts.toLocaleDateString('en-GB', { day: '2-digit', month: 'short' })

    points.push({
      timestamp: ts.toISOString(),
      label,
      temperatureC: temp,
      humidityPercent: hum,
      motionCount,
    })
  }

  return points
}

export const mockIoTBackend = {
  async getStatus(signal?: AbortSignal): Promise<SystemStatus> {
    await delay(180, signal)
    const sensors = computeDemoSensors()
    return {
      deviceId: 'ESP32-SMR-001',
      esp32Online: controlStore.esp32Online,
      backendConnected: true,
      operatingMode: controlStore.operatingMode,
      repellentState: controlStore.repellentState,
      motionDetected: sensors.motionDetected,
      temperatureC: sensors.temperatureC,
      humidityPercent: sensors.humidityPercent,
      lastDataReceivedAt: new Date().toISOString(),
      healthStatus: !controlStore.esp32Online
        ? 'offline'
        : controlStore.repellentState === 'ON'
          ? 'healthy'
          : 'healthy',
      errorMessage: null,
      protocolActive: 'DEMO (MQTT+WS Simulated)',
      isDemo: true,
    }
  },

  async getLatestSensors(signal?: AbortSignal): Promise<LatestSensorReading> {
    await delay(160, signal)
    const sensors = computeDemoSensors()
    return {
      temperatureC: sensors.temperatureC,
      humidityPercent: sensors.humidityPercent,
      motionDetected: sensors.motionDetected,
      motionEventsLastHour: 14,
      recordedAt: new Date().toISOString(),
      isDemo: true,
    }
  },

  async getSensorHistory(range: SensorRange, signal?: AbortSignal): Promise<SensorHistoryResponse> {
    await delay(260, signal)
    const points = generateHistoryPoints(range)
    const latest = points[points.length - 1]
    const avgTemp =
      points.reduce((acc, p) => acc + p.temperatureC, 0) / Math.max(1, points.length)
    const avgHum =
      points.reduce((acc, p) => acc + p.humidityPercent, 0) / Math.max(1, points.length)
    const totalMotion = points.reduce((acc, p) => acc + p.motionCount, 0)

    return {
      range,
      points,
      latestTemperatureC: latest?.temperatureC ?? 28.5,
      latestHumidityPercent: latest?.humidityPercent ?? 68.0,
      avgTemperatureC: Number(avgTemp.toFixed(1)),
      avgHumidityPercent: Number(avgHum.toFixed(1)),
      totalMotionEvents: totalMotion,
      isDemo: true,
    }
  },

  async getDeviceInfo(signal?: AbortSignal): Promise<DeviceInfo> {
    await delay(200, signal)
    return {
      deviceName: 'Smart Mosquito Repellent',
      deviceId: 'ESP32-SMR-001',
      board: 'ESP32 DevKit V1',
      firmwareVersion: 'v2.4.1-esp32',
      wifiSsid: 'SmartHome_IoT_2.4G',
      wifiSignalRssi: -54,
      wifiConnected: controlStore.esp32Online,
      ipAddress: '192.168.1.142',
      macAddress: 'A4:CF:12:8B:4D:90',
      uptimeSeconds: Math.floor((Date.now() - bootTimestamp) / 1000),
      lastCommunicationAt: new Date().toISOString(),
      communicationLatencyMs: 24,
      freeHeapBytes: 184320,
      healthChecks: {
        dht11Sensor: 'ok',
        pirSensor: 'ok',
        relayModule: 'ok',
        ntpSync: 'ok',
      },
      isDemo: true,
    }
  },

  async setOperatingMode(mode: OperatingMode): Promise<SystemStatus> {
    await delay(280)
    const prevMode = controlStore.operatingMode
    controlStore.operatingMode = mode
    if (mode === 'MANUAL_ON') {
      controlStore.repellentState = 'ON'
    } else if (mode === 'MANUAL_OFF') {
      controlStore.repellentState = 'OFF'
    }
    saveControlState(controlStore)
    const sensors = computeDemoSensors()
    appendActivity(
      'Operating Mode Changed',
      `Operating mode changed from ${prevMode.replace('_', ' ')} to ${mode.replace('_', ' ')} (Demo Mode).`,
      sensors.motionDetected,
    )
    return this.getStatus()
  },

  async controlRepellent(state: RepellentState): Promise<SystemStatus> {
    await delay(280)
    controlStore.repellentState = state
    controlStore.operatingMode = state === 'ON' ? 'MANUAL_ON' : 'MANUAL_OFF'
    saveControlState(controlStore)
    const sensors = computeDemoSensors()
    appendActivity(
      state === 'ON' ? 'Repellent Turned ON' : 'Repellent Turned OFF',
      `Repellent relay manually switched ${state} (Demo Mode).`,
      sensors.motionDetected,
    )
    return this.getStatus()
  },

  async listSchedules(signal?: AbortSignal): Promise<AutomationSchedule[]> {
    await delay(200, signal)
    return [...schedulesStore].sort((a, b) => a.startTime.localeCompare(b.startTime))
  },

  async createSchedule(payload: SchedulePayload): Promise<AutomationSchedule> {
    await delay(300)
    const created: AutomationSchedule = {
      id: `sched-${Date.now()}`,
      ...payload,
      syncedWithEsp32: true,
      updatedAt: new Date().toISOString(),
    }
    schedulesStore = [...schedulesStore, created]
    saveSchedules(schedulesStore)
    appendActivity(
      'Schedule Updated',
      `Created schedule "${created.label}" (${created.startTime}–${created.endTime}) and synced to ESP32.`,
      false,
    )
    return created
  },

  async updateSchedule(id: string, payload: SchedulePayload): Promise<AutomationSchedule> {
    await delay(280)
    const existing = schedulesStore.find((s) => s.id === id)
    if (!existing) {
      throw new ApiError('Schedule not found', { status: 404 })
    }
    const updated: AutomationSchedule = {
      ...existing,
      ...payload,
      syncedWithEsp32: true,
      updatedAt: new Date().toISOString(),
    }
    schedulesStore = schedulesStore.map((s) => (s.id === id ? updated : s))
    saveSchedules(schedulesStore)
    appendActivity(
      'Schedule Updated',
      `Updated schedule "${updated.label}" (${updated.startTime}–${updated.endTime}, ${updated.enabled ? 'Enabled' : 'Disabled'}).`,
      false,
    )
    return updated
  },

  async deleteSchedule(id: string): Promise<void> {
    await delay(260)
    const existing = schedulesStore.find((s) => s.id === id)
    schedulesStore = schedulesStore.filter((s) => s.id !== id)
    saveSchedules(schedulesStore)
    if (existing) {
      appendActivity(
        'Schedule Updated',
        `Deleted schedule "${existing.label}" (${existing.startTime}–${existing.endTime}).`,
        false,
      )
    }
  },

  async listActivities(
    params: ActivityQueryParams,
    signal?: AbortSignal,
  ): Promise<ActivityPageResponse> {
    await delay(220, signal)
    let filtered = [...activitiesStore]

    if (params.type && params.type !== 'ALL') {
      filtered = filtered.filter((item) => item.activity === params.type)
    }

    if (params.search?.trim()) {
      const q = params.search.trim().toLowerCase()
      filtered = filtered.filter(
        (item) =>
          item.activity.toLowerCase().includes(q) ||
          item.description.toLowerCase().includes(q) ||
          item.deviceMode.toLowerCase().includes(q),
      )
    }

    if (params.startDate) {
      const startMs = new Date(`${params.startDate}T00:00:00`).getTime()
      if (!Number.isNaN(startMs)) {
        filtered = filtered.filter((item) => new Date(item.timestamp).getTime() >= startMs)
      }
    }

    if (params.endDate) {
      const endMs = new Date(`${params.endDate}T23:59:59.999`).getTime()
      if (!Number.isNaN(endMs)) {
        filtered = filtered.filter((item) => new Date(item.timestamp).getTime() <= endMs)
      }
    }

    const pageSize = Math.max(1, params.pageSize ?? 8)
    const total = filtered.length
    const totalPages = Math.max(1, Math.ceil(total / pageSize))
    const page = Math.min(Math.max(1, params.page ?? 1), totalPages)
    const startIndex = (page - 1) * pageSize
    const items = filtered.slice(startIndex, startIndex + pageSize)

    return {
      items,
      total,
      page,
      pageSize,
      totalPages,
      isDemo: true,
    }
  },

  async login(credentials: LoginCredentials): Promise<LoginResponse> {
    await delay(250)
    if (!credentials.username.trim() || !credentials.password.trim()) {
      throw new ApiError('Username and password are required', { status: 400 })
    }
    const demoToken = `demo-session-${btoa(credentials.username.trim())}`
    setStoredAuthToken(demoToken)
    return {
      accessToken: demoToken,
      tokenType: 'bearer',
      user: {
        username: credentials.username.trim(),
        role: 'admin',
      },
    }
  },

  async logout(): Promise<void> {
    await delay(120)
    setStoredAuthToken(null)
  },

  async listAlerts(signal?: AbortSignal): Promise<SystemAlert[]> {
    await delay(140, signal)
    return [...alertsStore]
  },

  async acknowledgeAlert(alertId: string): Promise<SystemAlert> {
    await delay(180)
    const found = alertsStore.find((a) => a.id === alertId)
    if (!found) {
      throw new ApiError('Alert not found', { status: 404 })
    }
    const updated: SystemAlert = {
      ...found,
      acknowledged: true,
      acknowledgedAt: new Date().toISOString(),
      acknowledgedBy: 'demo-admin',
    }
    alertsStore = alertsStore.map((a) => (a.id === alertId ? updated : a))
    return updated
  },

  async getAnalytics(range: SensorRange, signal?: AbortSignal): Promise<AnalyticsSummary> {
    await delay(240, signal)
    const hourlyProfile: HourlyMotionBucket[] = Array.from({ length: 24 }, (_, h) => {
      const duskPeak = h >= 17 && h <= 21 ? 6 + ((h === 18 || h === 20) ? 5 : 2) : 1 + (h % 3)
      const risk = Math.min(96, Math.max(22, 38 + duskPeak * 5))
      return {
        hour: `${String(h).padStart(2, '0')}:00`,
        motionEvents: duskPeak,
        riskScore: risk,
      }
    })

    const sampleCount = range === 'day' ? 288 : range === 'week' ? 2016 : 8640
    return {
      range,
      sampleCount,
      mosquitoRiskIndex: 74,
      mosquitoRiskLevel: 'high',
      temperatureStats: {
        min: 25.8,
        max: 31.2,
        avg: 28.4,
        stdDev: 1.42,
      },
      humidityStats: {
        min: 59.0,
        max: 78.5,
        avg: 68.5,
        stdDev: 4.86,
      },
      peakMotionHour: '18:00',
      recommendedScheduleWindow: '18:00–19:00',
      insightSummary:
        'Demo Analytics: Climate averages 28.4°C / 68.5% RH (Mosquito Risk Index 74/100 - HIGH). Peak PIR activity occurs around 18:00–20:00, aligning with firmware dusk cycles.',
      hourlyProfile,
      isDemo: true,
    }
  },
}

