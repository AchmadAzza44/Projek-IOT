import { httpClient } from '@/services/api/httpClient'
import type { AutomationSchedule, SchedulePayload } from '@/types/iot'

export const scheduleApiService = {
  async list(signal?: AbortSignal): Promise<AutomationSchedule[]> {
    const { data } = await httpClient.get<AutomationSchedule[]>('/api/schedules', { signal })
    return data
  },

  async create(payload: SchedulePayload): Promise<AutomationSchedule> {
    const { data } = await httpClient.post<AutomationSchedule>('/api/schedules', payload)
    return data
  },

  async update(id: string, payload: SchedulePayload): Promise<AutomationSchedule> {
    const { data } = await httpClient.put<AutomationSchedule>(`/api/schedules/${id}`, payload)
    return data
  },

  async remove(id: string): Promise<void> {
    await httpClient.delete(`/api/schedules/${id}`)
  },
}

