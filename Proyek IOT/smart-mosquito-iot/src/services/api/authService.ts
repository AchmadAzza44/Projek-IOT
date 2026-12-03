import { httpClient, setStoredAuthToken } from '@/services/api/httpClient'
import type { AuthUser, LoginCredentials, LoginResponse } from '@/types/iot'

export const authApiService = {
  async login(credentials: LoginCredentials): Promise<LoginResponse> {
    const { data } = await httpClient.post<LoginResponse>('/api/auth/login', credentials)
    setStoredAuthToken(data.accessToken)
    return data
  },

  async getCurrentUser(signal?: AbortSignal): Promise<AuthUser> {
    const { data } = await httpClient.get<AuthUser>('/api/auth/me', { signal })
    return data
  },

  async logout(): Promise<void> {
    try {
      await httpClient.post('/api/auth/logout')
    } finally {
      setStoredAuthToken(null)
    }
  },
}

