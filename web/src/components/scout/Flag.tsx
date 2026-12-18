import { cn } from '@/lib/utils'

/** A status word ("Left the league", "Under 900 minutes"): quiet text on paper-3, never a coloured dot. */
export function Flag({ children, className, title }: { children: React.ReactNode; className?: string; title?: string }) {
  return (
    <span
      title={title}
      className={cn('inline-flex items-center rounded-sm bg-muted px-1.5 py-0.5 text-xs leading-4 text-ink-2', className)}
    >
      {children}
    </span>
  )
}
