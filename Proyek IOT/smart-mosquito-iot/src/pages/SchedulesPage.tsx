import { useCallback, useEffect, useMemo, useState, type FormEvent } from 'react'
import {
  CalendarClock,
  CheckCircle2,
  Clock,
  Lock,
  Pencil,
  Plus,
  ShieldAlert,
  Trash2,
} from 'lucide-react'
import { toast } from 'sonner'
import { ConfirmActionDialog } from '@/components/shared/ConfirmActionDialog'
import { DemoBadge } from '@/components/shared/DemoBadge'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'
import { Skeleton } from '@/components/ui/skeleton'
import { Switch } from '@/components/ui/switch'
import { useAuth } from '@/context/AuthContext'
import { useRealtime } from '@/context/RealtimeContext'
import { isValidTimeHHMM } from '@/lib/utils'
import { iotApi } from '@/services/api'
import { ApiError } from '@/services/api/httpClient'
import type { AutomationSchedule, SchedulePayload } from '@/types/iot'

function toMinutes(hhmm: string): number {
  const [h, m] = hhmm.split(':').map((v) => Number.parseInt(v, 10))
  return h * 60 + m
}

function computeNextScheduleInfo(schedules: AutomationSchedule[]): {
  statusLabel: string
  schedule: AutomationSchedule | null
  detail: string
} {
  const enabled = schedules.filter((s) => s.enabled)
  if (enabled.length === 0) {
    return {
      statusLabel: 'No Active Schedule',
      schedule: null,
      detail: 'Enable at least one schedule for automatic evening/night operation.',
    }
  }

  const now = new Date()
  const nowMinutes = now.getHours() * 60 + now.getMinutes()

  // Check if currently inside an active window
  const activeNow = enabled.find((s) => {
    const start = toMinutes(s.startTime)
    const end = toMinutes(s.endTime)
    return nowMinutes >= start && nowMinutes < end
  })

  if (activeNow) {
    const remaining = toMinutes(activeNow.endTime) - nowMinutes
    return {
      statusLabel: 'Running Now',
      schedule: activeNow,
      detail: `Active until ${activeNow.endTime} (${remaining} min remaining)`,
    }
  }

  // Otherwise find nearest upcoming today or tomorrow
  let bestSchedule: AutomationSchedule | null = null
  let bestDelta = Number.POSITIVE_INFINITY

  for (const s of enabled) {
    const start = toMinutes(s.startTime)
    const delta = start > nowMinutes ? start - nowMinutes : 1440 - nowMinutes + start
    if (delta < bestDelta) {
      bestDelta = delta
      bestSchedule = s
    }
  }

  const hours = Math.floor(bestDelta / 60)
  const mins = bestDelta % 60
  const eta = hours > 0 ? `in ${hours}h ${mins}m` : `in ${mins}m`

  return {
    statusLabel: 'Next Scheduled Cycle',
    schedule: bestSchedule,
    detail: bestSchedule
      ? `Starts at ${bestSchedule.startTime} (${eta})`
      : 'Waiting for next schedule',
  }
}

const EMPTY_FORM: SchedulePayload = {
  label: '',
  startTime: '18:00',
  endTime: '18:30',
  enabled: true,
}

export function SchedulesPage() {
  const { useMockMode } = useRealtime()
  const { isAuthenticated, openLoginModal } = useAuth()

  const [schedules, setSchedules] = useState<AutomationSchedule[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [busyId, setBusyId] = useState<string | null>(null)

  const [editorOpen, setEditorOpen] = useState(false)
  const [editingSchedule, setEditingSchedule] = useState<AutomationSchedule | null>(null)
  const [form, setForm] = useState<SchedulePayload>(EMPTY_FORM)
  const [isSaving, setIsSaving] = useState(false)

  const [deleteTarget, setDeleteTarget] = useState<AutomationSchedule | null>(null)
  const [isDeleting, setIsDeleting] = useState(false)

  const loadSchedules = useCallback(async (signal?: AbortSignal) => {
    setIsLoading(true)
    setError(null)
    try {
      const list = await iotApi.listSchedules(signal)
      if (!signal?.aborted) {
        setSchedules(list)
      }
    } catch (err) {
      if (err instanceof ApiError && err.isCanceled) return
      if (!signal?.aborted) {
        setError(err instanceof Error ? err.message : 'Failed to load schedules')
      }
    } finally {
      if (!signal?.aborted) {
        setIsLoading(false)
      }
    }
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    void loadSchedules(controller.signal)
    return () => controller.abort()
  }, [useMockMode, loadSchedules])

  const nextInfo = useMemo(() => computeNextScheduleInfo(schedules), [schedules])

  function requireAuth(): boolean {
    if (!isAuthenticated) {
      toast.info('Please sign in as Admin to modify schedules.')
      openLoginModal()
      return false
    }
    return true
  }

  function openCreateDialog() {
    if (!requireAuth()) return
    setEditingSchedule(null)
    setForm(EMPTY_FORM)
    setEditorOpen(true)
  }

  function openEditDialog(schedule: AutomationSchedule) {
    if (!requireAuth()) return
    setEditingSchedule(schedule)
    setForm({
      label: schedule.label,
      startTime: schedule.startTime,
      endTime: schedule.endTime,
      enabled: schedule.enabled,
    })
    setEditorOpen(true)
  }

  async function handleSaveSchedule(e: FormEvent) {
    e.preventDefault()
    if (!form.label.trim()) {
      toast.error('Please enter a schedule name.')
      return
    }
    if (!isValidTimeHHMM(form.startTime) || !isValidTimeHHMM(form.endTime)) {
      toast.error('Start and end time must use valid 24-hour HH:MM format.')
      return
    }
    if (toMinutes(form.endTime) <= toMinutes(form.startTime)) {
      toast.error('End time must be later than start time.')
      return
    }

    setIsSaving(true)
    try {
      if (editingSchedule) {
        const updated = await iotApi.updateSchedule(editingSchedule.id, {
          ...form,
          label: form.label.trim(),
        })
        setSchedules((prev) =>
          prev
            .map((s) => (s.id === updated.id ? updated : s))
            .sort((a, b) => a.startTime.localeCompare(b.startTime)),
        )
        toast.success(`Schedule "${updated.label}" confirmed and synced with ESP32`)
      } else {
        const created = await iotApi.createSchedule({
          ...form,
          label: form.label.trim(),
        })
        setSchedules((prev) =>
          [...prev, created].sort((a, b) => a.startTime.localeCompare(b.startTime)),
        )
        toast.success(`Schedule "${created.label}" created and synced with ESP32`)
      }
      setEditorOpen(false)
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Failed to save schedule'
      toast.error(`Backend rejected schedule update: ${msg}`)
    } finally {
      setIsSaving(false)
    }
  }

  async function handleToggleEnabled(schedule: AutomationSchedule, nextEnabled: boolean) {
    if (!requireAuth()) return
    setBusyId(schedule.id)
    try {
      const updated = await iotApi.updateSchedule(schedule.id, {
        label: schedule.label,
        startTime: schedule.startTime,
        endTime: schedule.endTime,
        enabled: nextEnabled,
      })
      setSchedules((prev) => prev.map((s) => (s.id === updated.id ? updated : s)))
      toast.success(
        `Schedule "${updated.label}" ${updated.enabled ? 'enabled' : 'disabled'} on ESP32`,
      )
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Failed to update schedule status'
      toast.error(msg)
    } finally {
      setBusyId(null)
    }
  }

  async function handleConfirmDelete() {
    if (!deleteTarget) return
    setIsDeleting(true)
    try {
      await iotApi.deleteSchedule(deleteTarget.id)
      setSchedules((prev) => prev.filter((s) => s.id !== deleteTarget.id))
      toast.success(`Schedule "${deleteTarget.label}" deleted and synced`)
      setDeleteTarget(null)
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Failed to delete schedule'
      toast.error(msg)
    } finally {
      setIsDeleting(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-slate-100">
              Automation Schedule
            </h1>
            {useMockMode ? <DemoBadge /> : null}
          </div>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Configure daily operating windows synced between FastAPI and ESP32 firmware.
          </p>
        </div>

        <Button onClick={openCreateDialog}>
          <Plus className="h-4 w-4" />
          Add Schedule
        </Button>
      </div>

      {/* Next Schedule Status Banner */}
      <Card className="border-emerald-200/80 bg-emerald-50/40 dark:border-emerald-900/50 dark:bg-emerald-950/20">
        <CardContent className="flex flex-col gap-3 p-5 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-3.5">
            <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-emerald-600 text-white dark:bg-emerald-500 dark:text-slate-950">
              <CalendarClock className="h-5 w-5" />
            </div>
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-emerald-700 dark:text-emerald-400">
                {nextInfo.statusLabel}
              </p>
              <p className="text-base font-semibold text-slate-900 dark:text-slate-100">
                {nextInfo.schedule
                  ? `${nextInfo.schedule.label} (${nextInfo.schedule.startTime}–${nextInfo.schedule.endTime})`
                  : 'None active'}
              </p>
              <p className="text-xs text-slate-600 dark:text-slate-400">{nextInfo.detail}</p>
            </div>
          </div>

          <div className="flex items-center gap-2 text-xs text-slate-600 dark:text-slate-400">
            <CheckCircle2 className="h-4 w-4 text-emerald-600 dark:text-emerald-400" />
            <span>Firmware defaults: 18:00–18:30 &amp; 20:00–20:30</span>
          </div>
        </CardContent>
      </Card>

      {error ? (
        <Card className="border-red-200 dark:border-red-900/60">
          <CardContent className="flex items-center gap-3 p-5 text-sm text-red-700 dark:text-red-300">
            <ShieldAlert className="h-5 w-5 shrink-0" />
            <span>Failed to load schedules from backend: {error}</span>
          </CardContent>
        </Card>
      ) : null}

      {/* Schedule List */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between border-b border-slate-100 pb-4 dark:border-slate-800">
          <div>
            <CardTitle>Configured Time Windows</CardTitle>
            <CardDescription>
              Changes are only marked complete after FastAPI confirms ESP32 synchronization.
            </CardDescription>
          </div>
          {!isAuthenticated ? (
            <Button variant="outline" size="sm" onClick={openLoginModal}>
              <Lock className="h-3.5 w-3.5" />
              Sign In to Edit
            </Button>
          ) : null}
        </CardHeader>

        <CardContent className="p-0">
          {isLoading ? (
            <div className="space-y-3 p-5">
              <Skeleton className="h-16 w-full" />
              <Skeleton className="h-16 w-full" />
            </div>
          ) : schedules.length === 0 ? (
            <div className="py-12 text-center text-sm text-slate-500 dark:text-slate-400">
              No automation schedules configured. Click <strong>Add Schedule</strong> to create one.
            </div>
          ) : (
            <div className="divide-y divide-slate-100 dark:divide-slate-800">
              {schedules.map((sched) => (
                <div
                  key={sched.id}
                  className="flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between"
                >
                  <div className="flex items-start gap-3.5">
                    <div className="mt-0.5 rounded-lg bg-slate-100 p-2.5 text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                      <Clock className="h-4 w-4" />
                    </div>
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-semibold text-slate-900 dark:text-slate-100">
                          {sched.label}
                        </span>
                        <Badge variant={sched.enabled ? 'default' : 'secondary'}>
                          {sched.enabled ? 'Enabled' : 'Disabled'}
                        </Badge>
                        <Badge variant={sched.syncedWithEsp32 ? 'outline' : 'warning'}>
                          {sched.syncedWithEsp32 ? 'ESP32 Synced' : 'Pending Sync'}
                        </Badge>
                      </div>
                      <p className="font-mono-num mt-1 text-sm font-medium text-emerald-700 dark:text-emerald-400">
                        {sched.startTime} – {sched.endTime}
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center justify-end gap-3">
                    <div className="flex items-center gap-2">
                      <span className="text-xs text-slate-500 dark:text-slate-400">
                        {sched.enabled ? 'Active' : 'Paused'}
                      </span>
                      <Switch
                        checked={sched.enabled}
                        disabled={busyId === sched.id}
                        onCheckedChange={(checked) => void handleToggleEnabled(sched, checked)}
                        aria-label={`Toggle ${sched.label}`}
                      />
                    </div>

                    <Button
                      variant="outline"
                      size="icon"
                      onClick={() => openEditDialog(sched)}
                      aria-label={`Edit ${sched.label}`}
                    >
                      <Pencil className="h-4 w-4" />
                    </Button>

                    <Button
                      variant="outline"
                      size="icon"
                      className="text-red-600 hover:bg-red-50 hover:text-red-700 dark:text-red-400 dark:hover:bg-red-950/50"
                      onClick={() => {
                        if (!requireAuth()) return
                        setDeleteTarget(sched)
                      }}
                      aria-label={`Delete ${sched.label}`}
                    >
                      <Trash2 className="h-4 w-4" />
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {/* Add / Edit Schedule Modal */}
      <Dialog open={editorOpen} onOpenChange={setEditorOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{editingSchedule ? 'Edit Schedule' : 'Add Automation Schedule'}</DialogTitle>
            <DialogDescription>
              Schedule times are saved via FastAPI and synchronized with the ESP32 RTC/NTP loop.
            </DialogDescription>
          </DialogHeader>

          <form onSubmit={handleSaveSchedule} className="space-y-4">
            <div className="space-y-1.5">
              <label className="text-xs font-medium text-slate-700 dark:text-slate-300">
                Schedule Label
              </label>
              <Input
                value={form.label}
                onChange={(e) => setForm((prev) => ({ ...prev, label: e.target.value }))}
                placeholder="e.g., Evening Dusk Cycle"
                required
              />
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div className="space-y-1.5">
                <label className="text-xs font-medium text-slate-700 dark:text-slate-300">
                  Start Time (24h)
                </label>
                <Input
                  type="time"
                  value={form.startTime}
                  onChange={(e) => setForm((prev) => ({ ...prev, startTime: e.target.value }))}
                  required
                />
              </div>

              <div className="space-y-1.5">
                <label className="text-xs font-medium text-slate-700 dark:text-slate-300">
                  End Time (24h)
                </label>
                <Input
                  type="time"
                  value={form.endTime}
                  onChange={(e) => setForm((prev) => ({ ...prev, endTime: e.target.value }))}
                  required
                />
              </div>
            </div>

            <div className="flex items-center justify-between rounded-lg border border-slate-200 p-3 dark:border-slate-800">
              <div>
                <p className="text-sm font-medium">Enable Schedule</p>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Run automatically when device is in AUTO mode
                </p>
              </div>
              <Switch
                checked={form.enabled}
                onCheckedChange={(checked) => setForm((prev) => ({ ...prev, enabled: checked }))}
              />
            </div>

            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setEditorOpen(false)}
                disabled={isSaving}
              >
                Cancel
              </Button>
              <Button type="submit" disabled={isSaving}>
                {isSaving ? 'Syncing with ESP32...' : 'Save & Sync'}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* Delete Confirmation */}
      <ConfirmActionDialog
        open={deleteTarget !== null}
        onOpenChange={(open) => {
          if (!open && !isDeleting) setDeleteTarget(null)
        }}
        title={`Delete "${deleteTarget?.label ?? 'schedule'}"?`}
        description="This schedule will be removed from the backend and ESP32 automation table."
        confirmLabel="Delete Schedule"
        destructive
        isPending={isDeleting}
        onConfirm={() => void handleConfirmDelete()}
      />
    </div>
  )
}

