import { httpClient } from '@/services/api/httpClient'
import type { ActivityPageResponse, ActivityQueryParams } from '@/types/iot'

export const activityApiService = {
  async list(params: ActivityQueryParams, signal?: AbortSignal): Promise<ActivityPageResponse> {
    const query: Record<string, string | number> = {
      page: params.page ?? 1,
      pageSize: params.pageSize ?? 10,
    }
    if (params.search?.trim()) query.search = params.search.trim()
    if (params.type && params.type !== 'ALL') query.type = params.type
    if (params.startDate) query.startDate = params.startDate
    if (params.endDate) query.endDate = params.endDate

    const { data } = await httpClient.get<ActivityPageResponse>('/api/activity', {
      params: query,
      signal,
    })
    return { ...data, isDemo: false }
  },
}

