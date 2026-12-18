import type { ReactNode } from 'react'
import { useReference } from '@/api/hooks'
import { formatDate } from '@/lib/format'
import { cn } from '@/lib/utils'

/**
 * Which data every screen is showing, from the API's meta, as a small pill in the navbar. The
 * pill shows the short form; the full sentence is what screen readers hear (and the tooltip).
 */
export function DataLine({ className }: { className?: string }) {
  const { data, isPending, isError } = useReference()
  let text = ''
  let short: ReactNode = null
  if (isError) {
    text = 'Data status unavailable: the local API could not be reached.'
    short = <span className="text-destructive">API offline</span>
  } else if (!isPending && data) {
    const { latest_final_gameweek: gw, data_as_of: asOf } = data.meta
    text = `${gw ? `Data to gameweek ${gw}, ` : 'Data '}updated ${formatDate(asOf)}`
    short = (
      <>
        <span className="text-foreground">{gw ? `Gameweek ${gw}` : 'Data'}</span>
        <span className="text-muted-foreground">{formatDate(asOf).replace(/ \d{4}$/, '')}</span>
      </>
    )
  }
  return (
    <p
      aria-live="polite"
      title={text || undefined}
      className={cn(
        'inline-flex h-8 shrink-0 items-center gap-2 whitespace-nowrap rounded-full border px-3 text-xs tabular-nums',
        !text && 'invisible',
        className,
      )}
    >
      <span aria-hidden className="contents">{short}</span>
      <span className="sr-only">{text}</span>
    </p>
  )
}
