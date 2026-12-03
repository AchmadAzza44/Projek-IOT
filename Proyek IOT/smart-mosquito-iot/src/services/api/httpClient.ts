import axios, { AxiosError, type AxiosInstance } from 'axios'
import { env } from '@/config/env'

const AUTH_TOKEN_KEY = 'smr_auth_token'
const API_MODE_KEY = 'smr_use_mock_api'

export class ApiError extends Error {
  status: number | null
  isNetworkError: boolean
  isCanceled: boolean

  constructor(
    message: string,
    options: { status?: number | null; isNetworkError?: boolean; isCanceled?: boolean } = {},
  ) {
    super(message)
    this.name = 'ApiError'
    this.status = options.status ?? null
    this.isNetworkError = options.isNetworkError ?? false
    this.isCanceled = options.isCanceled ?? false
  }
}

export function getStoredAuthToken(): string | null {
  try {
    return sessionStorage.getItem(AUTH_TOKEN_KEY)
  } catch {
    return null
  }
}

export function setStoredAuthToken(token: string | null): void {
  try {
    if (token) {
      sessionStorage.setItem(AUTH_TOKEN_KEY, token)
    } else {
      sessionStorage.removeItem(AUTH_TOKEN_KEY)
    }
  } catch {
    // Ignore storage access errors in restricted environments
  }
}

export function getUseMockApiPreference(): boolean {
  try {
    const saved = localStorage.getItem(API_MODE_KEY)
    if (saved === 'true') return true
    if (saved === 'false') return false
  } catch {
    // Ignore storage errors
  }
  return env.defaultUseMockApi
}

export function setUseMockApiPreference(useMock: boolean): void {
  try {
    localStorage.setItem(API_MODE_KEY, String(useMock))
  } catch {
    // Ignore storage errors
  }
}

export function normalizeApiError(error: unknown): ApiError {
  if (error instanceof ApiError) return error

  if (axios.isCancel(error)) {
    return new ApiError('Request canceled', { isCanceled: true })
  }

  if (axios.isAxiosError(error)) {
    const axiosErr = error as AxiosError<{ detail?: string; message?: string }>
    if (!axiosErr.response) {
      return new ApiError(
        'Cannot reach FastAPI backend. Check server status or switch to Demo mode in Settings.',
        { isNetworkError: true },
      )
    }
    const detail =
      axiosErr.response.data?.detail ||
      axiosErr.response.data?.message ||
      axiosErr.message ||
      'Request failed'
    return new ApiError(detail, { status: axiosErr.response.status })
  }

  if (error instanceof Error) {
    return new ApiError(error.message)
  }

  return new ApiError('Unexpected API error')
}

export const httpClient: AxiosInstance = axios.create({
  baseURL: env.apiBaseUrl,
  timeout: 8000,
  headers: {
    'Content-Type': 'application/json',
  },
})

httpClient.interceptors.request.use((config) => {
  const token = getStoredAuthToken()
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

httpClient.interceptors.response.use(
  (response) => response,
  (error) => Promise.reject(normalizeApiError(error)),
)

