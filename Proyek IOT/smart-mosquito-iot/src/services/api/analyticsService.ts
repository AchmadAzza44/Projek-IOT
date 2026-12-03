import { httpClient } from '@/services/api/httpClient'
import type { AnalyticsSummary, SensorRange } from '@/types/iot'

export const analyticsApiService = {
  async getSummary(range: SensorRange, signal?: AbortSignal): Promise<AnalyticsSummary> {
    const { data } = await httpClient.get<AnalyticsSummary>('/api/analytics', {
      params: { range },
      signal,
    })
    return { ...data, isDemo: false }
  },
}

