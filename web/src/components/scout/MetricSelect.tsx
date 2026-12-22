import { useId } from 'react'
import type { MetricOption } from '@/api/types'
import { groupStats } from '@/lib/stat-groups'
import { cn } from '@/lib/utils'

/** Every statistic the API can rank by, grouped as on the profile. */
export function MetricSelect({ metrics, value, onChange, label, hideLabel = false, placeholder, className }: {
  metrics: MetricOption[]
  value: string
  onChange: (metricId: string) => void
  label: string
  hideLabel?: boolean
  /** Text of an empty first choice; without it a statistic is always chosen. */
  placeholder?: string
  className?: string
}) {
  const id = useId()
  return (
    <div className={cn('flex min-w-0 items-center gap-2', className)}>
      <label htmlFor={id} className={hideLabel ? 'sr-only' : 'text-sm text-muted-foreground'}>{label}</label>
      <select
        id={id}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="h-9 min-w-0 flex-1 rounded-sm border border-input bg-card px-3 text-sm text-foreground pointer-coarse:h-11 focus-visible:outline-2 focus-visible:-outline-offset-1 focus-visible:outline-ring"
      >
        {placeholder && <option value="">{placeholder}</option>}
        {groupStats(metrics).map(({ group, items }) => (
          <optgroup key={group.id} label={group.title}>
            {items.map((m) => <option key={m.metric_id} value={m.metric_id}>{m.label}</option>)}
          </optgroup>
        ))}
      </select>
    </div>
  )
}
