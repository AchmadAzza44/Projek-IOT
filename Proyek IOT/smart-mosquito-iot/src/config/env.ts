const rawBaseUrl = import.meta.env.VITE_API_BASE_URL as string | undefined
const rawUseMock = import.meta.env.VITE_USE_MOCK_API as string | undefined
const rawPolling = import.meta.env.VITE_POLLING_INTERVAL_MS as string | undefined

const parsedPolling = Number.parseInt(rawPolling ?? '2500', 10)

// Empty string means same-origin proxy (e.g. Nginx HTTPS reverse proxy in Docker)
const resolvedBaseUrl =
  rawBaseUrl !== undefined ? rawBaseUrl.trim().replace(/\/+$/, '') : 'http://localhost:8000'

function deriveWsUrl(httpBase: string): string {
  if (!httpBase) {
    if (typeof window !== 'undefined') {
      const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
      return `${proto}//${window.location.host}/ws/status`
    }
    return 'ws://localhost:8000/ws/status'
  }
  const wsProto = httpBase.startsWith('https://') ? 'wss://' : 'ws://'
  return `${httpBase.replace(/^https?:\/\//, wsProto)}/ws/status`
}

export const env = {
  apiBaseUrl: resolvedBaseUrl,
  wsStatusUrl: deriveWsUrl(resolvedBaseUrl),
  defaultUseMockApi: rawUseMock ? rawUseMock.toLowerCase() === 'true' : true,
  defaultPollingIntervalMs:
    Number.isFinite(parsedPolling) && parsedPolling >= 1000 && parsedPolling <= 30000
      ? parsedPolling
      : 2500,
} as const
