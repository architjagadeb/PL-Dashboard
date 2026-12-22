import { cn } from '@/lib/utils'

// Written out in full so Tailwind finds them; dim to bright, one hue.
const STEPS = [
  'bg-scale-1 text-foreground', 'bg-scale-2 text-foreground', 'bg-scale-3 text-background',
  'bg-scale-4 text-background', 'bg-scale-5 text-background',
]

/** A percentile within the player's position: the number, on a shade from dim (low) to bright (high). */
export function PercentileChip({ percentile, className }: { percentile: number; className?: string }) {
  const step = Math.min(4, Math.max(0, Math.floor(percentile / 20)))
  return (
    <span data-step={step + 1} className={cn('inline-flex h-6 items-center rounded-sm px-2 text-sm font-medium tabular-nums', STEPS[step], className)}>
      <span className="sr-only">Percentile </span>{Math.round(percentile)}
    </span>
  )
}

/** What the shades mean, once per page. */
export function PercentileScale() {
  return (
    <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-muted-foreground">
      <span>Percentile in this group: low</span>
      <span aria-hidden className="flex overflow-hidden rounded-sm">
        {STEPS.map((c) => <span key={c} className={cn('h-3 w-7', c)} />)}
      </span>
      <span>high. High means more of it, which is not always good.</span>
    </p>
  )
}
