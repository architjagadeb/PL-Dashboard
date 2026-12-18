import { useRef } from 'react'
import type { StatValue } from '@/api/types'
import { formatNumber, STATE_REASON, unitSuffix } from '@/lib/format'
import { useCountUp } from '@/lib/motion'
import { cn } from '@/lib/utils'

interface Props {
  stat: StatValue
  /** Decimal places for the figure; integers keep none by default. */
  decimals?: number
  /** The statistic's unit, as the API gives it; only some units print a suffix. */
  unit?: string
  className?: string
  /** Overrides the reason given for a value with no figure (e.g. "Not applicable"). */
  reason?: string
  /** Count the figure up once on mount (skipped for zero, missing values and reduced motion). */
  animate?: boolean
}

/**
 * The one renderer for every API value. A recorded figure (including 0) prints in tabular numerals;
 * anything else draws a short rule (no figure), with the reason as text for screen readers and as a hover title.
 */
export function StatValueText({ stat, decimals, unit, className, reason: override, animate = false }: Props) {
  if (stat.state !== 'recorded' || stat.value === null) {
    const reason = override ?? (stat.state === 'recorded' ? STATE_REASON.missing : STATE_REASON[stat.state])
    return (
      <span className={cn('text-muted-foreground', className)} title={reason} data-state={stat.state}>
        <span aria-hidden data-mark="no-value" className="inline-block h-px w-3 align-middle bg-current" />
        <span className="sr-only">{reason}</span>
      </span>
    )
  }
  const suffix = unitSuffix(unit)
  return (
    <span className={cn('tabular-nums', className)} data-state="recorded">
      {animate ? <CountingFigure value={stat.value} decimals={decimals} /> : formatNumber(stat.value, decimals)}
      {suffix && <span className="text-[0.8em] text-muted-foreground">{' '}{suffix}</span>}
    </span>
  )
}

function CountingFigure({ value, decimals }: { value: number; decimals?: number }) {
  const ref = useRef<HTMLSpanElement>(null)
  // Every frame uses the final value's decimal places, so a counted 3 ends as "3", not "3.00".
  const places = decimals ?? (Number.isInteger(value) ? 0 : 2)
  useCountUp(ref, value, (n) => formatNumber(n, places))
  return <span ref={ref}>{formatNumber(value, decimals)}</span>
}
