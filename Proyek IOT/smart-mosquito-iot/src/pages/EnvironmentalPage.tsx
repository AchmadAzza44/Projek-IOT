import { useCallback, useEffect, useState } from 'react'
import {
  Activity,
  BarChart3,
  Clock,
  Droplets,
  FlaskConical,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Thermometer,
} from 'lucide-react'
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { DemoBadge } from '@/components/shared/DemoBadge'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { useRealtime } from '@/context/RealtimeContext'
import { useTheme } from '@/context/ThemeContext'
import { ApiError } from '@/services/api/httpClient'
import { iotApi } from '@/services/api'
import type { AnalyticsSummary, SensorHistoryResponse, SensorRange } from '@/types/iot'

const RANGE_LABELS: Record<SensorRange, string> = {
  day: 'Last 24 Hours',
  week: 'Last 7 Days',
  month: 'Last 30 Days',
}

export function EnvironmentalPage() {
  const { status, useMockMode } = useRealtime()
  const { theme } = useTheme()

  const [range, setRange] = useState<SensorRange>('day')
  const [history, setHistory] = useState<SensorHistoryResponse | null>(null)
  const [analytics, setAnalytics] = useState<AnalyticsSummary | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const loadHistory = useCallback(async (selectedRange: SensorRange, signal?: AbortSignal) => {
    setIsLoading(true)
    setError(null)
    try {
      const [historyRes, analyticsRes] = await Promise.all([
        iotApi.getSensorHistory(selectedRange, signal),
        iotApi.getAnalytics(selectedRange, signal),
      ])
      if (!signal?.aborted) {
        setHistory(historyRes)
        setAnalytics(analyticsRes)
      }
    } catch (err) {
      if (err instanceof ApiError && err.isCanceled) return
      if (!signal?.aborted) {
        setError(err instanceof Error ? err.message : 'Failed to load sensor history')
      }
    } finally {
      if (!signal?.aborted) {
        setIsLoading(false)
      }
    }
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    void loadHistory(range, controller.signal)
    return () => controller.abort()
  }, [range, useMockMode, loadHistory])

  const axisColor = theme === 'dark' ? '#94a3b8' : '#64748b'
  const gridColor = theme === 'dark' ? '#1e293b' : '#e2e8f0'
  const tooltipStyle = {
    backgroundColor: theme === 'dark' ? '#0f172a' : '#ffffff',
    borderColor: theme === 'dark' ? '#334155' : '#e2e8f0',
    borderRadius: '0.5rem',
    fontSize: '12px',
    color: theme === 'dark' ? '#f8fafc' : '#0f172a',
  }

  const latestTemp = status?.temperatureC ?? history?.latestTemperatureC ?? null
  const latestHumidity = status?.humidityPercent ?? history?.latestHumidityPercent ?? null
  const isDemo = Boolean(history?.isDemo || useMockMode)

  return (
    <div className="space-y-6">
      {/* Header & Range Filter */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100">
              Environmental Data
            </h1>
            {isDemo ? <DemoBadge label="DEMO SENSOR DATA" /> : null}
          </div>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Historical DHT11 temperature, relative humidity, and PIR motion trends.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Tabs value={range} onValueChange={(v) => setRange(v as SensorRange)}>
            <TabsList>
              <TabsTrigger value="day">Day</TabsTrigger>
              <TabsTrigger value="week">Week</TabsTrigger>
              <TabsTrigger value="month">Month</TabsTrigger>
            </TabsList>
          </Tabs>

          <Button
            variant="outline"
            size="icon"
            onClick={() => void loadHistory(range)}
            disabled={isLoading}
            aria-label="Reload environmental charts"
          >
            <RefreshCw className={`h-4 w-4 ${isLoading ? 'animate-spin' : ''}`} />
          </Button>
        </div>
      </div>

      {/* Explicit DEMO Notice */}
      {isDemo ? (
        <div className="flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50/90 px-4 py-3 text-xs text-amber-900 dark:border-amber-900/60 dark:bg-amber-950/40 dark:text-amber-200">
          <FlaskConical className="mt-0.5 h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400" />
          <div>
            <span className="font-semibold">DEMO DATA NOTICE:</span> Historical chart series below
            are generated by the isolated mock service because Demo Mode is active. Connect your
            FastAPI backend and disable Demo Mode in Settings to plot real ESP32 sensor readings.
          </div>
        </div>
      ) : null}

      {error ? (
        <Card className="border-red-200 dark:border-red-900/60">
          <CardContent className="flex items-center gap-3 p-5 text-sm text-red-700 dark:text-red-300">
            <ShieldAlert className="h-5 w-5 shrink-0" />
            <span>Unable to load environmental history: {error}</span>
          </CardContent>
        </Card>
      ) : null}

      {/* Latest Readings Summary Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardDescription className="font-medium">Latest Temperature</CardDescription>
            <Thermometer className="h-4 w-4 text-amber-500" />
          </CardHeader>
          <CardContent>
            <div className="font-mono-num text-2xl font-bold">
              {latestTemp !== null ? `${latestTemp.toFixed(1)} °C` : '—'}
            </div>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
              Period average:{' '}
              <span className="font-mono-num font-medium">
                {history ? `${history.avgTemperatureC.toFixed(1)} °C` : '—'}
              </span>
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardDescription className="font-medium">Latest Humidity</CardDescription>
            <Droplets className="h-4 w-4 text-sky-500" />
          </CardHeader>
          <CardContent>
            <div className="font-mono-num text-2xl font-bold">
              {latestHumidity !== null ? `${latestHumidity.toFixed(1)} %` : '—'}
            </div>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
              Period average:{' '}
              <span className="font-mono-num font-medium">
                {history ? `${history.avgHumidityPercent.toFixed(1)} %` : '—'}
              </span>
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardDescription className="font-medium">PIR Motion Triggers</CardDescription>
            <Activity className="h-4 w-4 text-emerald-500" />
          </CardHeader>
          <CardContent>
            <div className="font-mono-num text-2xl font-bold">
              {history ? history.totalMotionEvents : '—'}
            </div>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
              Window: {RANGE_LABELS[range]}
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Charts */}
      {isLoading && !history ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Skeleton className="h-80 w-full rounded-xl" />
          <Skeleton className="h-80 w-full rounded-xl" />
          <Skeleton className="h-80 w-full rounded-xl lg:col-span-2" />
        </div>
      ) : history && history.points.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center text-sm text-slate-500 dark:text-slate-400">
            No environmental telemetry recorded for {RANGE_LABELS[range].toLowerCase()}.
          </CardContent>
        </Card>
      ) : history ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          {/* Temperature Chart */}
          <Card>
            <CardHeader>
              <div className="flex items-center justify-between">
                <div>
                  <CardTitle>Temperature Over Time (°C)</CardTitle>
                  <CardDescription>{RANGE_LABELS[range]} — DHT11 Sensor</CardDescription>
                </div>
                {history.isDemo ? <DemoBadge label="DEMO" /> : null}
              </div>
            </CardHeader>
            <CardContent className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={history.points} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                  <defs>
                    <linearGradient id="tempFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#f59e0b" stopOpacity={0.3} />
                      <stop offset="95%" stopColor="#f59e0b" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke={gridColor} vertical={false} />
                  <XAxis dataKey="label" stroke={axisColor} fontSize={11} tickLine={false} />
                  <YAxis
                    stroke={axisColor}
                    fontSize={11}
                    tickLine={false}
                    domain={['dataMin - 2', 'dataMax + 2']}
                    unit="°C"
                  />
                  <Tooltip contentStyle={tooltipStyle} />
                  <Legend wrapperStyle={{ fontSize: '12px' }} />
                  <Area
                    type="monotone"
                    dataKey="temperatureC"
                    name="Temperature (°C)"
                    stroke="#f59e0b"
                    strokeWidth={2}
                    fill="url(#tempFill)"
                  />
                </AreaChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>

          {/* Humidity Chart */}
          <Card>
            <CardHeader>
              <div className="flex items-center justify-between">
                <div>
                  <CardTitle>Humidity Over Time (%)</CardTitle>
                  <CardDescription>{RANGE_LABELS[range]} — DHT11 Sensor</CardDescription>
                </div>
                {history.isDemo ? <DemoBadge label="DEMO" /> : null}
              </div>
            </CardHeader>
            <CardContent className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={history.points} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                  <defs>
                    <linearGradient id="humidityFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#0ea5e9" stopOpacity={0.3} />
                      <stop offset="95%" stopColor="#0ea5e9" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke={gridColor} vertical={false} />
                  <XAxis dataKey="label" stroke={axisColor} fontSize={11} tickLine={false} />
                  <YAxis
                    stroke={axisColor}
                    fontSize={11}
                    tickLine={false}
                    domain={[30, 100]}
                    unit="%"
                  />
                  <Tooltip contentStyle={tooltipStyle} />
                  <Legend wrapperStyle={{ fontSize: '12px' }} />
                  <Area
                    type="monotone"
                    dataKey="humidityPercent"
                    name="Humidity (%)"
                    stroke="#0ea5e9"
                    strokeWidth={2}
                    fill="url(#humidityFill)"
                  />
                </AreaChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>

          {/* PIR Motion Activity Chart */}
          <Card className="lg:col-span-2">
            <CardHeader>
              <div className="flex items-center justify-between">
                <div>
                  <CardTitle>PIR Motion Sensor Activity</CardTitle>
                  <CardDescription>
                    Detected motion trigger counts per interval ({RANGE_LABELS[range]})
                  </CardDescription>
                </div>
                {history.isDemo ? <DemoBadge label="DEMO" /> : null}
              </div>
            </CardHeader>
            <CardContent className="h-72">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={history.points} margin={{ top: 8, right: 12, left: -12, bottom: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke={gridColor} vertical={false} />
                  <XAxis dataKey="label" stroke={axisColor} fontSize={11} tickLine={false} />
                  <YAxis stroke={axisColor} fontSize={11} tickLine={false} allowDecimals={false} />
                  <Tooltip contentStyle={tooltipStyle} />
                  <Legend wrapperStyle={{ fontSize: '12px' }} />
                  <Bar
                    dataKey="motionCount"
                    name="Motion Events"
                    fill="#10b981"
                    radius={[4, 4, 0, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>

          {/* Data Analytics: Mosquito Risk Index & Statistical Insights */}
          {analytics ? (
            <Card className="lg:col-span-2">
              <CardHeader className="border-b border-slate-100 pb-4 dark:border-slate-800">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2.5">
                    <BarChart3 className="h-5 w-5 text-emerald-600 dark:text-emerald-400" />
                    <div>
                      <CardTitle>Environmental Data Analytics &amp; Mosquito Risk Index</CardTitle>
                      <CardDescription>
                        Statistical climate analysis ({analytics.sampleCount} samples) &amp;
                        schedule optimization
                      </CardDescription>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    {analytics.isDemo ? <DemoBadge label="DEMO ANALYTICS" /> : null}
                    <Badge
                      variant={
                        analytics.mosquitoRiskLevel === 'critical'
                          ? 'destructive'
                          : analytics.mosquitoRiskLevel === 'high' ||
                              analytics.mosquitoRiskLevel === 'moderate'
                            ? 'warning'
                            : 'default'
                      }
                    >
                      Risk: {analytics.mosquitoRiskIndex}/100 (
                      {analytics.mosquitoRiskLevel.toUpperCase()})
                    </Badge>
                  </div>
                </div>
              </CardHeader>

              <CardContent className="space-y-6 pt-5">
                {/* Insight Banner */}
                <div className="flex items-start gap-3 rounded-xl border border-emerald-200/80 bg-emerald-50/50 p-4 text-xs text-slate-700 dark:border-emerald-900/50 dark:bg-emerald-950/20 dark:text-slate-300">
                  <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600 dark:text-emerald-400" />
                  <p>{analytics.insightSummary}</p>
                </div>

                {/* Statistical Summary Grid */}
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
                  <div className="rounded-xl border border-slate-200/80 p-4 dark:border-slate-800">
                    <p className="text-xs font-medium text-slate-500 dark:text-slate-400">
                      Temperature Stats
                    </p>
                    <p className="font-mono-num mt-1 text-lg font-bold">
                      {analytics.temperatureStats.avg.toFixed(1)} °C{' '}
                      <span className="text-xs font-normal text-slate-500">
                        (σ {analytics.temperatureStats.stdDev})
                      </span>
                    </p>
                    <p className="font-mono-num mt-1 text-xs text-slate-500 dark:text-slate-400">
                      Min {analytics.temperatureStats.min.toFixed(1)}°C • Max{' '}
                      {analytics.temperatureStats.max.toFixed(1)}°C
                    </p>
                  </div>

                  <div className="rounded-xl border border-slate-200/80 p-4 dark:border-slate-800">
                    <p className="text-xs font-medium text-slate-500 dark:text-slate-400">
                      Humidity Stats
                    </p>
                    <p className="font-mono-num mt-1 text-lg font-bold">
                      {analytics.humidityStats.avg.toFixed(1)} %{' '}
                      <span className="text-xs font-normal text-slate-500">
                        (σ {analytics.humidityStats.stdDev})
                      </span>
                    </p>
                    <p className="font-mono-num mt-1 text-xs text-slate-500 dark:text-slate-400">
                      Min {analytics.humidityStats.min.toFixed(1)}% • Max{' '}
                      {analytics.humidityStats.max.toFixed(1)}%
                    </p>
                  </div>

                  <div className="rounded-xl border border-slate-200/80 p-4 dark:border-slate-800">
                    <p className="flex items-center gap-1.5 text-xs font-medium text-slate-500 dark:text-slate-400">
                      <Clock className="h-3.5 w-3.5" />
                      Peak Motion Hour
                    </p>
                    <p className="font-mono-num mt-1 text-lg font-bold text-amber-600 dark:text-amber-400">
                      {analytics.peakMotionHour}
                    </p>
                    <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                      Highest PIR activity window
                    </p>
                  </div>

                  <div className="rounded-xl border border-slate-200/80 p-4 dark:border-slate-800">
                    <p className="text-xs font-medium text-slate-500 dark:text-slate-400">
                      Recommended AUTO Window
                    </p>
                    <p className="font-mono-num mt-1 text-lg font-bold text-emerald-600 dark:text-emerald-400">
                      {analytics.recommendedScheduleWindow}
                    </p>
                    <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
                      Data-driven schedule suggestion
                    </p>
                  </div>
                </div>

                {/* 24-Hour Risk & Motion Profile Chart */}
                {analytics.hourlyProfile.length > 0 ? (
                  <div className="h-72">
                    <ResponsiveContainer width="100%" height="100%">
                      <ComposedChart
                        data={analytics.hourlyProfile}
                        margin={{ top: 8, right: 12, left: -12, bottom: 0 }}
                      >
                        <CartesianGrid strokeDasharray="3 3" stroke={gridColor} vertical={false} />
                        <XAxis dataKey="hour" stroke={axisColor} fontSize={11} tickLine={false} />
                        <YAxis
                          yAxisId="left"
                          stroke={axisColor}
                          fontSize={11}
                          tickLine={false}
                          allowDecimals={false}
                        />
                        <YAxis
                          yAxisId="right"
                          orientation="right"
                          stroke="#f59e0b"
                          fontSize={11}
                          tickLine={false}
                          domain={[0, 100]}
                        />
                        <Tooltip contentStyle={tooltipStyle} />
                        <Legend wrapperStyle={{ fontSize: '12px' }} />
                        <Bar
                          yAxisId="left"
                          dataKey="motionEvents"
                          name="Motion Events"
                          fill="#10b981"
                          radius={[4, 4, 0, 0]}
                        />
                        <Line
                          yAxisId="right"
                          type="monotone"
                          dataKey="riskScore"
                          name="Mosquito Risk Score (0-100)"
                          stroke="#f59e0b"
                          strokeWidth={2}
                          dot={false}
                        />
                      </ComposedChart>
                    </ResponsiveContainer>
                  </div>
                ) : null}
              </CardContent>
            </Card>
          ) : null}
        </div>
      ) : null}
    </div>
  )
}

