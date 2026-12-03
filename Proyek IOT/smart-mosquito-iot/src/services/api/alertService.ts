import { httpClient } from '@/services/api/httpClient'
import type { SystemAlert } from '@/types/iot'

export const alertApiService = {
  async list(signal?: AbortSignal): Promise<SystemAlert[]> {
    const { data } = await httpClient.get<SystemAlert[]>('/api/alerts', { signal })
    return data
  },

  async acknowledge(alertId: string): Promise<SystemAlert> {
    const { data } = await httpClient.post<SystemAlert>(`/api/alerts/${alertId}/ack`)
    return data
  },
}

