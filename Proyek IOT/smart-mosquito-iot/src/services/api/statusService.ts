import { httpClient } from '@/services/api/httpClient'
import type { SystemStatus } from '@/types/iot'

export const statusApiService = {
  async getStatus(signal?: AbortSignal): Promise<SystemStatus> {
    const { data } = await httpClient.get<SystemStatus>('/api/status', { signal })
    return { ...data, isDemo: false }
  },
}

