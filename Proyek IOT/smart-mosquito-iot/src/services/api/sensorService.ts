import { httpClient } from '@/services/api/httpClient'
import type { LatestSensorReading, SensorHistoryResponse, SensorRange } from '@/types/iot'

export const sensorApiService = {
  async getLatest(signal?: AbortSignal): Promise<LatestSensorReading> {
    const { data } = await httpClient.get<LatestSensorReading>('/api/sensors/latest', { signal })
    return { ...data, isDemo: false }
  },

  async getHistory(range: SensorRange, signal?: AbortSignal): Promise<SensorHistoryResponse> {
    const { data } = await httpClient.get<SensorHistoryResponse>('/api/sensors/history', {
      params: { range },
      signal,
    })
    return { ...data, isDemo: false }
  },
}

