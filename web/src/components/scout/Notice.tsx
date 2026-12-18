import { Info } from 'lucide-react'
import type { Notice as NoticeData } from '@/api/types'
import { cn } from '@/lib/utils'

/** One limitation or context sentence: a ruled line with an icon, never a coloured box. */
export function Notice({ children, className }: { children: React.ReactNode; className?: string }) {
  return (
    <p className={cn('flex gap-2.5 border-t py-2.5 text-sm text-ink-2', className)}>
      <Info aria-hidden className="mt-0.5 size-4 shrink-0 text-muted-foreground" />
      <span>{children}</span>
    </p>
  )
}

/** The API's notices, in its order, optionally leaving some codes to be shown elsewhere. */
export function NoticeList({ notices, omit = [], label = 'Notes on this data', className }: {
  notices: NoticeData[]
  omit?: string[]
  label?: string
  className?: string
}) {
  const shown = notices.filter((n) => !omit.includes(n.code))
  if (shown.length === 0) return null
  return (
    <section aria-label={label} className={cn('border-b', className)}>
      {shown.map((n) => (
        <Notice key={n.code}>{n.message}</Notice>
      ))}
    </section>
  )
}
