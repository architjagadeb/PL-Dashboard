import { useEffect, useRef, useState } from 'react'
import { cn } from '@/lib/utils'

const DELAY = 400

/** A number that is sent after a short pause (or on leaving the field), and follows outside changes. */
export function NumberField({ label, value, onChange, max, step = 1, placeholder = 'Any', unit, className }: {
  label: string
  value: number | null
  onChange: (value: number | null) => void
  max?: number
  step?: number
  placeholder?: string
  unit?: string
  className?: string
}) {
  const shown = value === null ? '' : String(value)
  const [text, setText] = useState(shown)
  const [synced, setSynced] = useState(shown)
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined)

  if (shown !== synced) {
    setSynced(shown)
    if (text === '' || Number(text) !== value) setText(shown)
  }
  useEffect(() => () => clearTimeout(timer.current), [])

  function commit(next: string) {
    clearTimeout(timer.current)
    const n = next.trim() === '' ? null : Number(next)
    if (n !== null && (!Number.isFinite(n) || n < 0 || (max !== undefined && n > max))) return
    if (n !== value) onChange(n)
  }

  return (
    <label className={cn('flex items-center justify-between gap-3 text-sm text-ink-2', className)}>
      <span>{label}{unit && <span className="text-muted-foreground"> ({unit})</span>}</span>
      <input
        type="number"
        inputMode="decimal"
        min={0}
        max={max}
        step={step}
        value={text}
        placeholder={placeholder}
        onChange={(e) => {
          const next = e.target.value
          setText(next)
          clearTimeout(timer.current)
          timer.current = setTimeout(() => commit(next), DELAY)
        }}
        onBlur={(e) => commit(e.target.value)}
        className="h-9 w-24 rounded-sm border border-input bg-card px-3 text-right tabular-nums text-foreground placeholder:text-muted-foreground pointer-coarse:h-11 focus-visible:outline-2 focus-visible:-outline-offset-1 focus-visible:outline-ring"
      />
    </label>
  )
}
