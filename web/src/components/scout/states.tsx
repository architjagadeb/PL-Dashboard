import { lazy, Suspense, type ReactNode } from 'react'
import { useLocation } from 'react-router'
import { AlertTriangle, RotateCw, Unplug } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import { ApiError } from '@/api/client'
import { Button } from '@/components/ui/button'
import { describeError } from '@/lib/errors'
import { cn } from '@/lib/utils'
import type { FigureName } from './EmptyFigure'

const EmptyFigure = lazy(() => import('./EmptyFigure'))

type Heading = 'h1' | 'h2' | 'h3'

/** A grey block in the shape of what is loading. Pulses only when motion is allowed. */
export function Skeleton({ className }: { className?: string }) {
  return <span aria-hidden className={cn('block rounded-md bg-muted motion-safe:animate-pulse', className)} />
}

/** Skeleton rows in the shape of the table they stand in for; announced once, politely. */
export function LoadingRows({ rows = 8, columns = 4, label = 'Loading' }: { rows?: number; columns?: number; label?: string }) {
  return (
    <div role="status" aria-live="polite" className="divide-y border-y">
      <span className="sr-only">{label}</span>
      {Array.from({ length: rows }, (_, r) => (
        <div key={r} aria-hidden className="grid h-14 items-center gap-6" style={{ gridTemplateColumns: `2fr repeat(${columns - 1}, minmax(0, 1fr))` }}>
          {Array.from({ length: columns }, (_, c) => (
            <Skeleton key={c} className={cn('h-3', c === 0 ? 'w-2/3' : 'w-1/2')} />
          ))}
        </div>
      ))}
    </div>
  )
}

/**
 * A page while its code loads (route-level lazy loading): a title bar and a few rows, announced
 * once. The main region pads every page but the full-bleed landing page, so only there does this
 * add the page container itself.
 */
export function PageLoading() {
  const bleed = useLocation().pathname === '/'
  return (
    <div role="status" aria-live="polite" className={cn('space-y-6', bleed && 'mx-auto w-full max-w-7xl px-8 py-10 max-[60rem]:px-6')}>
      <span className="sr-only">Loading page</span>
      <Skeleton className="h-9 w-48" />
      <div aria-hidden className="space-y-3">
        <Skeleton className="h-4 w-full max-w-xl" />
        <Skeleton className="h-4 w-2/3 max-w-md" />
      </div>
    </div>
  )
}

/** The player page while it loads: the header card, the action bar and three statistic cards. */
export function LoadingProfile({ label }: { label: string }) {
  return (
    <div role="status" aria-live="polite" className="space-y-6">
      <span className="sr-only">{label}</span>
      <div aria-hidden className="rounded-xl border bg-card p-8 max-[60rem]:p-5">
        <Skeleton className="h-12 w-64 max-w-full" />
        <Skeleton className="mt-3 h-5 w-40" />
        <div className="mt-8 grid grid-cols-6 gap-3 max-[75rem]:grid-cols-3 max-[30rem]:grid-cols-2">
          {Array.from({ length: 6 }, (_, i) => <Skeleton key={i} className="h-21" />)}
        </div>
      </div>
      <div aria-hidden className="flex h-14 items-center gap-6 border-b">
        <Skeleton className="h-3 w-28" />
        <Skeleton className="h-3 w-24" />
      </div>
      <div aria-hidden className="grid grid-cols-3 items-start gap-4 max-[75rem]:grid-cols-2 max-[48rem]:grid-cols-1">
        {[5, 7, 4].map((rows, i) => (
          <div key={i} className={cn('rounded-xl border bg-card p-6', i > 0 && 'max-[48rem]:hidden', i > 1 && 'max-[75rem]:hidden')}>
            <div className="flex items-center gap-3">
              <Skeleton className="size-10 rounded-full" />
              <Skeleton className="h-5 w-32" />
            </div>
            <div className="mt-4">
              {Array.from({ length: rows }, (_, r) => (
                <div key={r} className="flex items-center justify-between gap-4 border-t py-4 first:border-t-0">
                  <Skeleton className="h-4 w-2/5" />
                  <Skeleton className="h-6 w-14" />
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

/** Cards in a grid while they load (the landing page's saved players). */
export function LoadingCards({ count, label, className }: { count: number; label: string; className?: string }) {
  return (
    <div role="status" aria-live="polite" className={className}>
      <span className="sr-only">{label}</span>
      {Array.from({ length: count }, (_, i) => (
        <div key={i} aria-hidden className="flex min-h-32 flex-col justify-between rounded-lg border bg-card p-5">
          <Skeleton className="h-5 w-3/4" />
          <Skeleton className="h-4 w-1/2" />
        </div>
      ))}
    </div>
  )
}

/**
 * The one empty state: a line drawing (or an icon in a soft circle), a title, one line and the
 * action that fills the area. The drawing is decoration; the title carries the meaning.
 */
export function EmptyState({
  title,
  children,
  action,
  figure,
  icon,
  as: H = 'h2',
  className,
}: {
  title: string
  children?: ReactNode
  action?: ReactNode
  figure?: FigureName
  icon?: LucideIcon
  as?: Heading
  className?: string
}) {
  return (
    <div className={cn('flex flex-col items-center rounded-xl border bg-card px-6 py-12 text-center', className)}>
      {figure ? <Figure name={figure} /> : icon ? <IconCircle icon={icon} /> : null}
      <H className="mt-5 text-section font-semibold first:mt-0">{title}</H>
      {children && <div className="mt-2 max-w-prose text-ink-2 [&>p+p]:mt-2">{children}</div>}
      {action && <div className="mt-6 flex flex-wrap justify-center gap-2">{action}</div>}
    </div>
  )
}

/** The one error state: what went wrong, what to do, and Try again. */
export function ErrorState({ error, onRetry, as: H = 'h2', className }: { error: unknown; onRetry?: () => void; as?: Heading; className?: string }) {
  const { title, detail } = describeError(error)
  const offline = error instanceof ApiError && error.code === 'network_error'
  return (
    <div role="alert" className={cn('flex flex-col items-center rounded-xl border bg-card px-6 py-12 text-center', className)}>
      <IconCircle icon={offline ? Unplug : AlertTriangle} tone="destructive" />
      <H className="mt-5 text-section font-semibold">{title}</H>
      <p className="mt-2 max-w-prose text-ink-2">{detail}</p>
      {onRetry && (
        <Button className="mt-6" onClick={onRetry}>
          <RotateCw aria-hidden />
          Try again
        </Button>
      )}
    </div>
  )
}

function IconCircle({ icon: Icon, tone }: { icon: LucideIcon; tone?: 'destructive' }) {
  return (
    <span className={cn('flex size-14 items-center justify-center rounded-full bg-muted', tone === 'destructive' ? 'text-destructive' : 'text-ink-2')}>
      <Icon aria-hidden className="size-6" />
    </span>
  )
}

/**
 * The drawing, sized and coloured by .empty-figure. It needs IntersectionObserver; without it
 * (old browsers, the test DOM) the state shows no drawing. Under reduced motion it holds still.
 */
function Figure({ name }: { name: FigureName }) {
  if (typeof IntersectionObserver === 'undefined') return null
  return (
    <div aria-hidden className="empty-figure aspect-[5/4] w-40 motion-reduce:pointer-events-none">
      <Suspense fallback={null}><EmptyFigure name={name} /></Suspense>
    </div>
  )
}
