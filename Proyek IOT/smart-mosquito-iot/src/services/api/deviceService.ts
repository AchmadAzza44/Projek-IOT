import { httpClient } from '@/services/api/httpClient'
import type { DeviceInfo, OperatingMode, RepellentState, SystemStatus } from '@/types/iot'

export const deviceApiService = {
  async getDeviceInfo(signal?: AbortSignal): Promise<DeviceInfo> {
    const { data } = await httpClient.get<DeviceInfo>('/api/device', { signal })
    return { ...data, isDemo: false }
  },

  async setOperatingMode(mode: OperatingMode): Promise<SystemStatus> {
    const { data } = await httpClient.post<SystemStatus>('/api/device/mode', { mode })
    return { ...data, isDemo: false }
  },

  async controlRepellent(action: RepellentState): Promise<SystemStatus> {
    const { data } = await httpClient.post<SystemStatus>('/api/device/control', {
      state: action,
    })
    return { ...data, isDemo: false }
  },
}

