import { AlertTriangle, RotateCw } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { describeError } from '@/lib/errors'
import { cn } from '@/lib/utils'

/** Skeleton rows in the shape of the table they stand in for; announced once, politely. */
export function LoadingRows({ rows = 8, columns = 4, label = 'Loading' }: { rows?: number; columns?: number; label?: string }) {
  return (
    <div role="status" aria-live="polite" className="divide-y border-y">
      <span className="sr-only">{label}</span>
      {Array.from({ length: rows }, (_, r) => (
        <div key={r} aria-hidden className="grid h-14 items-center gap-6" style={{ gridTemplateColumns: `2fr repeat(${columns - 1}, minmax(0, 1fr))` }}>
          {Array.from({ length: columns }, (_, c) => (
            <span key={c} className={cn('h-3 rounded-sm bg-muted motion-safe:animate-pulse', c === 0 ? 'w-2/3' : 'w-1/2')} />
          ))}
        </div>
      ))}
    </div>
  )
}

/** What belongs here, and the one action that fills it. */
export function EmptyState({ title, children, action }: { title: string; children?: React.ReactNode; action?: React.ReactNode }) {
  return (
    <div className="border-y py-12">
      <h2 className="text-section font-semibold">{title}</h2>
      {children && <p className="mt-1 max-w-prose text-ink-2">{children}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const { title, detail } = describeError(error)
  return (
    <div role="alert" className="border-y py-10">
      <h2 className="flex items-center gap-2 text-section font-semibold">
        <AlertTriangle aria-hidden className="size-5 text-destructive" />
        {title}
      </h2>
      <p className="mt-1 max-w-prose text-ink-2">{detail}</p>
      {onRetry && (
        <Button variant="outline" className="mt-4" onClick={onRetry}>
          <RotateCw aria-hidden />
          Try again
        </Button>
      )}
    </div>
  )
}
