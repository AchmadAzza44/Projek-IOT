import { activityApiService } from '@/services/api/activityService'
import { alertApiService } from '@/services/api/alertService'
import { analyticsApiService } from '@/services/api/analyticsService'
import { authApiService } from '@/services/api/authService'
import { deviceApiService } from '@/services/api/deviceService'
import { getUseMockApiPreference } from '@/services/api/httpClient'
import { scheduleApiService } from '@/services/api/scheduleService'
import { sensorApiService } from '@/services/api/sensorService'
import { statusApiService } from '@/services/api/statusService'
import { mockIoTBackend } from '@/services/mock/mockIoTBackend'
import type {
  ActivityPageResponse,
  ActivityQueryParams,
  AnalyticsSummary,
  AutomationSchedule,
  DeviceInfo,
  LatestSensorReading,
  LoginCredentials,
  LoginResponse,
  OperatingMode,
  RepellentState,
  SchedulePayload,
  SensorHistoryResponse,
  SensorRange,
  SystemAlert,
  SystemStatus,
} from '@/types/iot'

function isMockEnabled(): boolean {
  return getUseMockApiPreference()
}

export const iotApi = {
  isMockMode(): boolean {
    return isMockEnabled()
  },

  getStatus(signal?: AbortSignal): Promise<SystemStatus> {
    return isMockEnabled() ? mockIoTBackend.getStatus(signal) : statusApiService.getStatus(signal)
  },

  getLatestSensors(signal?: AbortSignal): Promise<LatestSensorReading> {
    return isMockEnabled()
      ? mockIoTBackend.getLatestSensors(signal)
      : sensorApiService.getLatest(signal)
  },

  getSensorHistory(range: SensorRange, signal?: AbortSignal): Promise<SensorHistoryResponse> {
    return isMockEnabled()
      ? mockIoTBackend.getSensorHistory(range, signal)
      : sensorApiService.getHistory(range, signal)
  },

  getAnalytics(range: SensorRange, signal?: AbortSignal): Promise<AnalyticsSummary> {
    return isMockEnabled()
      ? mockIoTBackend.getAnalytics(range, signal)
      : analyticsApiService.getSummary(range, signal)
  },

  listAlerts(signal?: AbortSignal): Promise<SystemAlert[]> {
    return isMockEnabled() ? mockIoTBackend.listAlerts(signal) : alertApiService.list(signal)
  },

  acknowledgeAlert(alertId: string): Promise<SystemAlert> {
    return isMockEnabled()
      ? mockIoTBackend.acknowledgeAlert(alertId)
      : alertApiService.acknowledge(alertId)
  },

  getDeviceInfo(signal?: AbortSignal): Promise<DeviceInfo> {
    return isMockEnabled()
      ? mockIoTBackend.getDeviceInfo(signal)
      : deviceApiService.getDeviceInfo(signal)
  },

  setOperatingMode(mode: OperatingMode): Promise<SystemStatus> {
    return isMockEnabled()
      ? mockIoTBackend.setOperatingMode(mode)
      : deviceApiService.setOperatingMode(mode)
  },

  controlRepellent(state: RepellentState): Promise<SystemStatus> {
    return isMockEnabled()
      ? mockIoTBackend.controlRepellent(state)
      : deviceApiService.controlRepellent(state)
  },

  listSchedules(signal?: AbortSignal): Promise<AutomationSchedule[]> {
    return isMockEnabled()
      ? mockIoTBackend.listSchedules(signal)
      : scheduleApiService.list(signal)
  },

  createSchedule(payload: SchedulePayload): Promise<AutomationSchedule> {
    return isMockEnabled()
      ? mockIoTBackend.createSchedule(payload)
      : scheduleApiService.create(payload)
  },

  updateSchedule(id: string, payload: SchedulePayload): Promise<AutomationSchedule> {
    return isMockEnabled()
      ? mockIoTBackend.updateSchedule(id, payload)
      : scheduleApiService.update(id, payload)
  },

  deleteSchedule(id: string): Promise<void> {
    return isMockEnabled() ? mockIoTBackend.deleteSchedule(id) : scheduleApiService.remove(id)
  },

  listActivities(
    params: ActivityQueryParams,
    signal?: AbortSignal,
  ): Promise<ActivityPageResponse> {
    return isMockEnabled()
      ? mockIoTBackend.listActivities(params, signal)
      : activityApiService.list(params, signal)
  },

  login(credentials: LoginCredentials): Promise<LoginResponse> {
    return isMockEnabled() ? mockIoTBackend.login(credentials) : authApiService.login(credentials)
  },

  logout(): Promise<void> {
    return isMockEnabled() ? mockIoTBackend.logout() : authApiService.logout()
  },
}
