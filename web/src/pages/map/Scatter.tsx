import { type MouseEvent, useRef, useState } from 'react'
import { useNavigate } from 'react-router'
import type { MetricOption } from '@/api/types'
import { formatNumber } from '@/lib/format'
import { PER_90_DECIMALS } from '@/lib/stat-groups'
import { cn } from '@/lib/utils'

export interface Point {
  id: string
  name: string
  club: string
  x: number
  y: number
  minutes: number | null
  /** Index of the likeliest type, and how likely; null without types. */
  type: number | null
  share: number | null
  saved: boolean
}

const REACH = 28 // px from a point at which the pointer picks it
const LABELS = 8

/** A type is a colour and a shape, so neither carries it alone. */
export function Mark({ type, className }: { type: number | null; className?: string }) {
  return (
    <span
      aria-hidden
      className={cn('block size-2.5', type === null ? 'rounded-full bg-bar'
        : type === 0 ? 'rounded-full bg-type-1' : type === 1 ? 'rotate-45 bg-type-2' : 'bg-type-3', className)}
    />
  )
}

const niceMax = (v: number) => {
  const step = 10 ** Math.floor(Math.log10(v || 1))
  return Math.ceil((v || 1) / (step / 2)) * (step / 2)
}

/**
 * Every player as a point. The nearest one to the pointer is read out above the plot and opens on a
 * click. The table under it has the same players as links, for the keyboard and screen readers.
 */
export function Scatter({ points, x, y, typeNames }: { points: Point[]; x: MetricOption; y: MetricOption; typeNames: string[] }) {
  const navigate = useNavigate()
  const box = useRef<HTMLDivElement>(null)
  const [near, setNear] = useState<string | null>(null)
  const range = (values: number[]) => {
    const low = Math.min(0, ...values)
    return { low: low < 0 ? -niceMax(-low) : 0, high: niceMax(Math.max(0, ...values)) }
  }
  const xs = range(points.map((p) => p.x))
  const ys = range(points.map((p) => p.y))
  const px = (p: Point) => ((p.x - xs.low) / (xs.high - xs.low)) * 100
  const py = (p: Point) => ((p.y - ys.low) / (ys.high - ys.low)) * 100

  function nearest(event: MouseEvent) {
    const r = box.current!.getBoundingClientRect()
    let best: Point | null = null
    let distance = REACH
    for (const p of points) {
      const d = Math.hypot(event.clientX - r.left - (px(p) / 100) * r.width, event.clientY - r.top - (1 - py(p) / 100) * r.height)
      if (d < distance) { best = p; distance = d }
    }
    return best
  }

  // Names for saved players first, then whoever is furthest out, skipping any that would overlap.
  const labelled: Point[] = []
  const order = [...points].sort((a, b) => Number(b.saved) - Number(a.saved) || Math.max(px(b), py(b)) - Math.max(px(a), py(a)))
  for (const p of order) {
    if (labelled.length >= LABELS) break
    if (labelled.every((q) => Math.abs(px(q) - px(p)) > 16 || Math.abs(py(q) - py(p)) > 5)) labelled.push(p)
  }
  const current = points.find((p) => p.id === near)

  return (
    <figure aria-hidden className="rounded-xl border bg-card p-6 max-[60rem]:p-4">
      <p className="min-h-12 text-sm text-ink-2 sm:min-h-6">
        {current ? (
          <>
            <span className="font-medium text-foreground">{current.name}</span> {current.club}: {formatNumber(current.x, PER_90_DECIMALS)} {x.label},{' '}
            {formatNumber(current.y, PER_90_DECIMALS)} {y.label}
            {current.type !== null && `, ${Math.round((current.share ?? 0) * 100)}% ${typeNames[current.type]}`}
          </>
        ) : 'Point at or tap a player to read the figures, then click or tap again to open the profile.'}
      </p>
      <p className="mt-4 text-sm text-muted-foreground">↑ {y.label}</p>
      <div className="mt-2 flex gap-2">
        <div className="flex w-8 shrink-0 flex-col justify-between text-right text-xs text-muted-foreground tabular-nums">
          <span>{formatNumber(ys.high)}</span><span>{formatNumber(ys.low)}</span>
        </div>
        <div
          ref={box}
          // Mouse only: a finger lifting would clear the player before its tap arrives.
          onPointerMove={(e) => { if (e.pointerType === 'mouse') setNear(nearest(e)?.id ?? null) }}
          onPointerLeave={(e) => { if (e.pointerType === 'mouse') setNear(null) }}
          onClick={(e) => {
            const p = nearest(e)
            // The first tap on a touch screen reads the player out; the second opens the profile.
            if (p && p.id === near) navigate(`/players/${encodeURIComponent(p.id)}`)
            else setNear(p?.id ?? null)
          }}
          className={cn('relative h-[30rem] min-w-0 flex-1 border-b border-l max-[60rem]:h-96', current && 'cursor-pointer')}
        >
          {[25, 50, 75].map((g) => <span key={g} className="absolute inset-x-0 h-px bg-border/60" style={{ bottom: `${g}%` }} />)}
          {points.map((p) => (
            <span key={p.id} className="absolute" style={{ left: `${px(p)}%`, bottom: `${py(p)}%` }}>
              <Mark
                type={p.type}
                className={cn('-translate-x-1/2 translate-y-1/2 ring-2 ring-card', p.saved && 'size-3.5 ring-foreground', near === p.id && 'size-4 ring-foreground')}
              />
            </span>
          ))}
          {labelled.map((p) => (
            <span
              key={p.id}
              className={cn('pointer-events-none absolute translate-y-1/2 text-xs whitespace-nowrap text-ink-2 [text-shadow:0_0_3px_var(--card),0_0_3px_var(--card),0_0_3px_var(--card)]', px(p) > 70 ? '-translate-x-full pr-3' : 'pl-3')}
              style={{ left: `${px(p)}%`, bottom: `${py(p)}%` }}
            >
              {p.name}
            </span>
          ))}
        </div>
      </div>
      <div className="mt-1 ml-10 flex justify-between text-xs text-muted-foreground tabular-nums">
        <span>{formatNumber(xs.low)}</span><span>{formatNumber(xs.high)}</span>
      </div>
      <p className="mt-1 text-right text-sm text-muted-foreground">{x.label} →</p>
    </figure>
  )
}
