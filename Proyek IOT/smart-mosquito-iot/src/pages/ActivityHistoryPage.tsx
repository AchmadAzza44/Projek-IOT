import { useCallback, useEffect, useState } from 'react'
import { ChevronLeft, ChevronRight, FilterX, RefreshCw, Search, ShieldAlert } from 'lucide-react'
import { DemoBadge } from '@/components/shared/DemoBadge'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select'
import { Skeleton } from '@/components/ui/skeleton'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { useRealtime } from '@/context/RealtimeContext'
import { formatTimestamp } from '@/lib/utils'
import { iotApi } from '@/services/api'
import { ApiError } from '@/services/api/httpClient'
import type { ActivityPageResponse, ActivityType } from '@/types/iot'

const ACTIVITY_TYPES: (ActivityType | 'ALL')[] = [
  'ALL',
  'Device Connected',
  'Motion Detected',
  'Repellent Turned ON',
  'Repellent Turned OFF',
  'Operating Mode Changed',
  'Device Disconnected',
  'Schedule Triggered',
  'Schedule Updated',
]

function getActivityBadgeVariant(activity: ActivityType) {
  switch (activity) {
    case 'Device Connected':
    case 'Repellent Turned ON':
    case 'Schedule Triggered':
      return 'default' as const
    case 'Motion Detected':
    case 'Operating Mode Changed':
    case 'Schedule Updated':
      return 'warning' as const
    case 'Device Disconnected':
      return 'destructive' as const
    case 'Repellent Turned OFF':
    default:
      return 'secondary' as const
  }
}

export function ActivityHistoryPage() {
  const { useMockMode } = useRealtime()

  const [search, setSearch] = useState('')
  const [activityType, setActivityType] = useState<ActivityType | 'ALL'>('ALL')
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [page, setPage] = useState(1)
  const pageSize = 8

  const [response, setResponse] = useState<ActivityPageResponse | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const fetchActivities = useCallback(
    async (signal?: AbortSignal) => {
      setIsLoading(true)
      setError(null)
      try {
        const data = await iotApi.listActivities(
          {
            search,
            type: activityType,
            startDate: startDate || undefined,
            endDate: endDate || undefined,
            page,
            pageSize,
          },
          signal,
        )
        if (!signal?.aborted) {
          setResponse(data)
        }
      } catch (err) {
        if (err instanceof ApiError && err.isCanceled) return
        if (!signal?.aborted) {
          setError(err instanceof Error ? err.message : 'Failed to load activity logs')
        }
      } finally {
        if (!signal?.aborted) {
          setIsLoading(false)
        }
      }
    },
    [search, activityType, startDate, endDate, page],
  )

  useEffect(() => {
    const controller = new AbortController()
    const debounce = window.setTimeout(() => {
      void fetchActivities(controller.signal)
    }, 150)

    return () => {
      window.clearTimeout(debounce)
      controller.abort()
    }
  }, [fetchActivities, useMockMode])

  function resetFilters() {
    setSearch('')
    setActivityType('ALL')
    setStartDate('')
    setEndDate('')
    setPage(1)
  }

  const hasFilters = Boolean(search || activityType !== 'ALL' || startDate || endDate)

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100">
              Activity History
            </h1>
            {response?.isDemo || useMockMode ? <DemoBadge /> : null}
          </div>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Audit trail of device connections, PIR detections, mode switches, and relay actions.
          </p>
        </div>

        <Button
          variant="outline"
          size="sm"
          onClick={() => void fetchActivities()}
          disabled={isLoading}
        >
          <RefreshCw className={`h-4 w-4 ${isLoading ? 'animate-spin' : ''}`} />
          Refresh Logs
        </Button>
      </div>

      {/* Filters Card */}
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-sm">Filter &amp; Search</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-5">
            <div className="relative lg:col-span-2">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
              <Input
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value)
                  setPage(1)
                }}
                placeholder="Search activity, mode, or notes..."
                className="pl-9"
              />
            </div>

            <Select
              value={activityType}
              onValueChange={(val) => {
                setActivityType(val as ActivityType | 'ALL')
                setPage(1)
              }}
            >
              <SelectTrigger aria-label="Filter by activity type">
                <SelectValue placeholder="All Activities" />
              </SelectTrigger>
              <SelectContent>
                {ACTIVITY_TYPES.map((type) => (
                  <SelectItem key={type} value={type}>
                    {type === 'ALL' ? 'All Activity Types' : type}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>

            <Input
              type="date"
              value={startDate}
              onChange={(e) => {
                setStartDate(e.target.value)
                setPage(1)
              }}
              aria-label="Start date"
              title="Start date"
            />

            <div className="flex gap-2">
              <Input
                type="date"
                value={endDate}
                onChange={(e) => {
                  setEndDate(e.target.value)
                  setPage(1)
                }}
                aria-label="End date"
                title="End date"
              />
              {hasFilters ? (
                <Button
                  variant="outline"
                  size="icon"
                  onClick={resetFilters}
                  title="Clear filters"
                  aria-label="Clear filters"
                >
                  <FilterX className="h-4 w-4" />
                </Button>
              ) : null}
            </div>
          </div>
        </CardContent>
      </Card>

      {error ? (
        <Card className="border-red-200 dark:border-red-900/60">
          <CardContent className="flex items-center gap-3 p-5 text-sm text-red-700 dark:text-red-300">
            <ShieldAlert className="h-5 w-5 shrink-0" />
            <span>Failed to load activity history: {error}</span>
          </CardContent>
        </Card>
      ) : null}

      {/* Activity Table */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between border-b border-slate-100 pb-4 dark:border-slate-800">
          <div>
            <CardTitle>Event Log</CardTitle>
            <CardDescription>
              {response
                ? `Showing ${response.items.length} of ${response.total} recorded events`
                : 'Loading event history...'}
            </CardDescription>
          </div>
        </CardHeader>

        <CardContent className="p-0">
          {isLoading && !response ? (
            <div className="space-y-2.5 p-5">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </div>
          ) : !response || response.items.length === 0 ? (
            <div className="py-12 text-center text-sm text-slate-500 dark:text-slate-400">
              No activity logs match your current filters.
            </div>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Timestamp</TableHead>
                  <TableHead>Aktivitas</TableHead>
                  <TableHead>Mode Perangkat</TableHead>
                  <TableHead>Status Obat Nyamuk</TableHead>
                  <TableHead>Sensor PIR</TableHead>
                  <TableHead>Keterangan</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {response.items.map((item) => (
                  <TableRow key={item.id}>
                    <TableCell className="font-mono-num whitespace-nowrap text-xs text-slate-600 dark:text-slate-400">
                      {formatTimestamp(item.timestamp)}
                    </TableCell>
                    <TableCell className="whitespace-nowrap">
                      <Badge variant={getActivityBadgeVariant(item.activity)}>
                        {item.activity}
                      </Badge>
                    </TableCell>
                    <TableCell className="whitespace-nowrap font-mono-num text-xs font-medium">
                      {item.deviceMode.replace('_', ' ')}
                    </TableCell>
                    <TableCell className="whitespace-nowrap">
                      <Badge variant={item.repellentStatus === 'ON' ? 'default' : 'secondary'}>
                        {item.repellentStatus}
                      </Badge>
                    </TableCell>
                    <TableCell className="whitespace-nowrap">
                      <Badge variant={item.pirDetected ? 'warning' : 'outline'}>
                        {item.pirDetected ? 'Motion' : 'Clear'}
                      </Badge>
                    </TableCell>
                    <TableCell className="min-w-[240px] text-xs text-slate-600 dark:text-slate-300">
                      {item.description}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>

        {/* Pagination */}
        {response && response.total > 0 ? (
          <div className="flex flex-col items-center justify-between gap-3 border-t border-slate-100 px-5 py-3.5 sm:flex-row dark:border-slate-800">
            <span className="text-xs text-slate-500 dark:text-slate-400">
              Page <strong>{response.page}</strong> of <strong>{response.totalPages}</strong> (
              {response.total} total)
            </span>
            <div className="flex items-center gap-2">
              <Button
                variant="outline"
                size="sm"
                disabled={response.page <= 1 || isLoading}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
              >
                <ChevronLeft className="h-4 w-4" />
                Previous
              </Button>
              <Button
                variant="outline"
                size="sm"
                disabled={response.page >= response.totalPages || isLoading}
                onClick={() => setPage((p) => Math.min(response.totalPages, p + 1))}
              >
                Next
                <ChevronRight className="h-4 w-4" />
              </Button>
            </div>
          </div>
        ) : null}
      </Card>
    </div>
  )
}

