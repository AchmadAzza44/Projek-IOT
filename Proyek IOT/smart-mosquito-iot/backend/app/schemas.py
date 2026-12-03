from typing import Literal
from pydantic import BaseModel, Field

OperatingMode = Literal["AUTO", "MANUAL_ON", "MANUAL_OFF"]
RepellentState = Literal["ON", "OFF"]
HealthStatus = Literal["healthy", "degraded", "offline"]
SensorRange = Literal["day", "week", "month"]
SubsystemHealth = Literal["ok", "warning", "error"]
AlertSeverity = Literal["info", "warning", "critical"]
AlertCategory = Literal["TEMPERATURE", "HUMIDITY", "MOTION", "CONNECTIVITY"]
RiskLevel = Literal["low", "moderate", "high", "critical"]


class SystemStatus(BaseModel):
    deviceId: str
    esp32Online: bool
    backendConnected: bool
    operatingMode: OperatingMode
    repellentState: RepellentState
    motionDetected: bool
    temperatureC: float | None = None
    humidityPercent: float | None = None
    lastDataReceivedAt: str
    healthStatus: HealthStatus
    errorMessage: str | None = None
    protocolActive: str = "MQTT+WebSocket+REST"


class LatestSensorReading(BaseModel):
    temperatureC: float
    humidityPercent: float
    motionDetected: bool
    motionEventsLastHour: int
    recordedAt: str


class SensorHistoryPoint(BaseModel):
    timestamp: str
    label: str
    temperatureC: float
    humidityPercent: float
    motionCount: int


class SensorHistoryResponse(BaseModel):
    range: SensorRange
    points: list[SensorHistoryPoint]
    latestTemperatureC: float
    latestHumidityPercent: float
    avgTemperatureC: float
    avgHumidityPercent: float
    totalMotionEvents: int
    isDemo: bool = False


class DeviceHealthChecks(BaseModel):
    dht11Sensor: SubsystemHealth
    pirSensor: SubsystemHealth
    relayModule: SubsystemHealth
    ntpSync: SubsystemHealth


class DeviceInfo(BaseModel):
    deviceName: str
    deviceId: str
    board: str
    firmwareVersion: str
    wifiSsid: str
    wifiSignalRssi: int
    wifiConnected: bool
    ipAddress: str
    macAddress: str
    uptimeSeconds: int
    lastCommunicationAt: str
    communicationLatencyMs: int
    freeHeapBytes: int
    healthChecks: DeviceHealthChecks


class ModeCommandRequest(BaseModel):
    mode: OperatingMode


class ControlCommandRequest(BaseModel):
    state: RepellentState


class AutomationSchedule(BaseModel):
    id: str
    label: str
    startTime: str
    endTime: str
    enabled: bool
    syncedWithEsp32: bool
    updatedAt: str


class SchedulePayload(BaseModel):
    label: str = Field(min_length=1, max_length=80)
    startTime: str = Field(pattern=r"^([01]\d|2[0-3]):([0-5]\d)$")
    endTime: str = Field(pattern=r"^([01]\d|2[0-3]):([0-5]\d)$")
    enabled: bool = True


class ActivityLog(BaseModel):
    id: str
    timestamp: str
    activity: str
    deviceMode: OperatingMode
    repellentStatus: RepellentState
    pirDetected: bool
    description: str


class ActivityPageResponse(BaseModel):
    items: list[ActivityLog]
    total: int
    page: int
    pageSize: int
    totalPages: int


class SystemAlert(BaseModel):
    id: str
    severity: AlertSeverity
    category: AlertCategory
    title: str
    message: str
    triggeredAt: str
    acknowledged: bool
    acknowledgedAt: str | None = None
    acknowledgedBy: str | None = None


class MetricStats(BaseModel):
    min: float
    max: float
    avg: float
    stdDev: float


class HourlyMotionBucket(BaseModel):
    hour: str
    motionEvents: int
    riskScore: int


class AnalyticsSummary(BaseModel):
    range: SensorRange
    sampleCount: int
    mosquitoRiskIndex: int
    mosquitoRiskLevel: RiskLevel
    temperatureStats: MetricStats
    humidityStats: MetricStats
    peakMotionHour: str
    recommendedScheduleWindow: str
    insightSummary: str
    hourlyProfile: list[HourlyMotionBucket]
    isDemo: bool = False


class LoginCredentials(BaseModel):
    username: str
    password: str


class AuthUser(BaseModel):
    username: str
    role: Literal["admin"] = "admin"


class LoginResponse(BaseModel):
    accessToken: str
    tokenType: str = "bearer"
    user: AuthUser


class Esp32SyncRequest(BaseModel):
    deviceId: str = "ESP32-SMR-001"
    firmwareVersion: str = "v2.5.0-esp32-mqtt-tls"
    temperatureC: float | None = None
    humidityPercent: float | None = None
    pirMotion: bool = False
    repellentState: RepellentState = "OFF"
    localMode: OperatingMode = "AUTO"
    buttonChanged: bool = False
    wifiSsid: str = ""
    wifiSignalRssi: int = -100
    ipAddress: str = "0.0.0.0"
    macAddress: str = "00:00:00:00:00:00"
    uptimeSeconds: int = 0
    freeHeapBytes: int = 0
    ntpSynced: bool = False


class Esp32ScheduleWindow(BaseModel):
    startTime: str
    endTime: str


class Esp32SyncResponse(BaseModel):
    operatingMode: OperatingMode
    repellentState: RepellentState
    commandSeq: int
    schedules: list[Esp32ScheduleWindow]
    serverTimeIso: str
