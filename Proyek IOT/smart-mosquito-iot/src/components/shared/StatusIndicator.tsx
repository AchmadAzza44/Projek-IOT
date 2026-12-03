import { cn } from '@/lib/utils'

export type IndicatorTone = 'active' | 'inactive' | 'error' | 'warning'

interface StatusIndicatorProps {
  tone: IndicatorTone
  label: string
  pulse?: boolean
  className?: string
}

const toneStyles: Record<IndicatorTone, { dot: string; text: string }> = {
  active: {
    dot: 'bg-emerald-500',
    text: 'text-emerald-700 dark:text-emerald-300',
  },
  inactive: {
    dot: 'bg-slate-400 dark:bg-slate-500',
    text: 'text-slate-600 dark:text-slate-400',
  },
  warning: {
    dot: 'bg-amber-500',
    text: 'text-amber-700 dark:text-amber-300',
  },
  error: {
    dot: 'bg-red-500',
    text: 'text-red-700 dark:text-red-300',
  },
}

export function StatusIndicator({
  tone,
  label,
  pulse = false,
  className,
}: StatusIndicatorProps) {
  const styles = toneStyles[tone]

  return (
    <span className={cn('inline-flex items-center gap-2 text-xs font-medium', styles.text, className)}>
      <span className="relative flex h-2.5 w-2.5">
        {pulse && tone === 'active' ? (
          <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-75" />
        ) : null}
        <span className={cn('relative inline-flex h-2.5 w-2.5 rounded-full', styles.dot)} />
      </span>
      <span>{label}</span>
    </span>
  )
}

