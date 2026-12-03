import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError } from '@/services/api/httpClient'

interface UsePollingOptions<T> {
  fetcher: (signal: AbortSignal) => Promise<T>
  intervalMs: number
  enabled?: boolean
  pauseWhenHidden?: boolean
}

interface UsePollingResult<T> {
  data: T | null
  error: ApiError | null
  isLoading: boolean
  isRefreshing: boolean
  lastUpdatedAt: string | null
  refetch: () => Promise<void>
  setData: React.Dispatch<React.SetStateAction<T | null>>
}

/**
 * Polling hook with AbortController cancellation and in-flight request deduplication
 * so overlapping requests never accumulate across route changes or slow networks.
 */
export function usePolling<T>({
  fetcher,
  intervalMs,
  enabled = true,
  pauseWhenHidden = true,
}: UsePollingOptions<T>): UsePollingResult<T> {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const [isLoading, setIsLoading] = useState<boolean>(true)
  const [isRefreshing, setIsRefreshing] = useState<boolean>(false)
  const [lastUpdatedAt, setLastUpdatedAt] = useState<string | null>(null)

  const fetcherRef = useRef(fetcher)

  useEffect(() => {
    fetcherRef.current = fetcher
  }, [fetcher])

  const inFlightRef = useRef(false)
  const abortControllerRef = useRef<AbortController | null>(null)
  const mountedRef = useRef(true)

  const execute = useCallback(async (isInitial = false) => {
    if (inFlightRef.current) return

    inFlightRef.current = true
    const controller = new AbortController()
    abortControllerRef.current = controller

    if (isInitial) {
      setIsLoading(true)
    } else {
      setIsRefreshing(true)
    }

    try {
      const result = await fetcherRef.current(controller.signal)
      if (!mountedRef.current || controller.signal.aborted) return
      setData(result)
      setError(null)
      setLastUpdatedAt(new Date().toISOString())
    } catch (err) {
      if (!mountedRef.current || controller.signal.aborted) return
      if (err instanceof ApiError && err.isCanceled) return
      const normalized =
        err instanceof ApiError
          ? err
          : new ApiError(err instanceof Error ? err.message : 'Failed to fetch data')
      setError(normalized)
    } finally {
      inFlightRef.current = false
      if (mountedRef.current) {
        setIsLoading(false)
        setIsRefreshing(false)
      }
    }
  }, [])

  useEffect(() => {
    mountedRef.current = true
    if (!enabled) {
      return () => {
        mountedRef.current = false
        abortControllerRef.current?.abort()
        inFlightRef.current = false
      }
    }

    void execute(true)

    const timerId = window.setInterval(() => {
      if (pauseWhenHidden && document.visibilityState === 'hidden') return
      void execute(false)
    }, intervalMs)

    const handleVisibility = () => {
      if (document.visibilityState === 'visible') {
        void execute(false)
      }
    }

    document.addEventListener('visibilitychange', handleVisibility)

    return () => {
      mountedRef.current = false
      window.clearInterval(timerId)
      document.removeEventListener('visibilitychange', handleVisibility)
      abortControllerRef.current?.abort()
      inFlightRef.current = false
    }
  }, [enabled, intervalMs, pauseWhenHidden, execute])

  const refetch = useCallback(async () => {
    abortControllerRef.current?.abort()
    inFlightRef.current = false
    await execute(false)
  }, [execute])

  return {
    data,
    error,
    isLoading,
    isRefreshing,
    lastUpdatedAt,
    refetch,
    setData,
  }
}
