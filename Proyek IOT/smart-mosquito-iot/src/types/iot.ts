export type OperatingMode = 'AUTO' | 'MANUAL_ON' | 'MANUAL_OFF'
export type RepellentState = 'ON' | 'OFF'
export type ConnectivityState = 'ONLINE' | 'OFFLINE'
export type SensorRange = 'day' | 'week' | 'month'
export type TransportMode = 'websocket' | 'polling' | 'mqtt'
export type AlertSeverity = 'info' | 'warning' | 'critical'
export type AlertCategory = 'TEMPERATURE' | 'HUMIDITY' | 'MOTION' | 'CONNECTIVITY'
export type RiskLevel = 'low' | 'moderate' | 'high' | 'critical'

export type ActivityType =
  | 'Device Connected'
  | 'Device Disconnected'
  | 'Motion Detected'
  | 'Repellent Turned ON'
  | 'Repellent Turned OFF'
  | 'Operating Mode Changed'
  | 'Schedule Triggered'
  | 'Schedule Updated'

export interface SystemStatus {
  deviceId: string
  esp32Online: boolean
  backendConnected: boolean
  operatingMode: OperatingMode
  repellentState: RepellentState
  motionDetected: boolean
  temperatureC: number | null
  humidityPercent: number | null
  lastDataReceivedAt: string
  healthStatus: 'healthy' | 'degraded' | 'offline'
  errorMessage?: string | null
  protocolActive?: string
  isDemo?: boolean
}

export interface LatestSensorReading {
  temperatureC: number
  humidityPercent: number
  motionDetected: boolean
  motionEventsLastHour: number
  recordedAt: string
  isDemo?: boolean
}

export interface SensorHistoryPoint {
  timestamp: string
  label: string
  temperatureC: number
  humidityPercent: number
  motionCount: number
}

export interface SensorHistoryResponse {
  range: SensorRange
  points: SensorHistoryPoint[]
  latestTemperatureC: number
  latestHumidityPercent: number
  avgTemperatureC: number
  avgHumidityPercent: number
  totalMotionEvents: number
  isDemo: boolean
}

export interface DeviceInfo {
  deviceName: string
  deviceId: string
  board: string
  firmwareVersion: string
  wifiSsid: string
  wifiSignalRssi: number
  wifiConnected: boolean
  ipAddress: string
  macAddress: string
  uptimeSeconds: number
  lastCommunicationAt: string
  communicationLatencyMs: number
  freeHeapBytes: number
  healthChecks: {
    dht11Sensor: 'ok' | 'warning' | 'error'
    pirSensor: 'ok' | 'warning' | 'error'
    relayModule: 'ok' | 'warning' | 'error'
    ntpSync: 'ok' | 'warning' | 'error'
  }
  isDemo?: boolean
}

export interface AutomationSchedule {
  id: string
  label: string
  startTime: string // HH:MM (24h)
  endTime: string // HH:MM (24h)
  enabled: boolean
  syncedWithEsp32: boolean
  updatedAt: string
}

export interface SchedulePayload {
  label: string
  startTime: string
  endTime: string
  enabled: boolean
}

export interface ActivityLog {
  id: string
  timestamp: string
  activity: ActivityType
  deviceMode: OperatingMode
  repellentStatus: RepellentState
  pirDetected: boolean
  description: string
}

export interface ActivityQueryParams {
  search?: string
  type?: ActivityType | 'ALL'
  startDate?: string
  endDate?: string
  page?: number
  pageSize?: number
}

export interface ActivityPageResponse {
  items: ActivityLog[]
  total: number
  page: number
  pageSize: number
  totalPages: number
  isDemo?: boolean
}

export interface SystemAlert {
  id: string
  severity: AlertSeverity
  category: AlertCategory
  title: string
  message: string
  triggeredAt: string
  acknowledged: boolean
  acknowledgedAt?: string | null
  acknowledgedBy?: string | null
}

export interface MetricStats {
  min: number
  max: number
  avg: number
  stdDev: number
}

export interface HourlyMotionBucket {
  hour: string
  motionEvents: number
  riskScore: number
}

export interface AnalyticsSummary {
  range: SensorRange
  sampleCount: number
  mosquitoRiskIndex: number
  mosquitoRiskLevel: RiskLevel
  temperatureStats: MetricStats
  humidityStats: MetricStats
  peakMotionHour: string
  recommendedScheduleWindow: string
  insightSummary: string
  hourlyProfile: HourlyMotionBucket[]
  isDemo: boolean
}

export interface AuthUser {
  username: string
  role: 'admin'
}

export interface LoginCredentials {
  username: string
  password: string
}

export interface LoginResponse {
  accessToken: string
  tokenType: string
  user: AuthUser
}
