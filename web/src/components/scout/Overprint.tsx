import type { CSSProperties, ReactNode, Ref } from 'react'
import { overprintSizes } from '@/lib/overprint'
import { cn } from '@/lib/utils'

/**
 * The signature of the app: a very large head that crosses from paper onto the blue field, with `main`
 * under it on paper and `side` on the field. Under 60rem nothing crosses: the field is a block of its own.
 */
export function Overprint({ lines, id, above, main, side, sideFirst = false, max, compact = false, headRef, className }: {
  lines: string[]
  id?: string
  above?: ReactNode
  main: ReactNode
  side: ReactNode
  /** On narrow screens, put the field before the main content. */
  sideFirst?: boolean
  /** The largest the head may be, in percent of the container's width. */
  max?: number
  /** Shorter: the field starts at a fixed place, so what is under the head has room, and only long heads cross. */
  compact?: boolean
  headRef?: Ref<HTMLHeadingElement>
  className?: string
}) {
  const { size, cut, narrow } = overprintSizes(lines, max)
  const style = {
    '--cut': compact ? '52%' : `${cut.toFixed(1)}%`,
    '--size': `max(2.75rem, ${size.toFixed(2)}cqi)`,
    '--size-narrow': `max(2.25rem, ${narrow.toFixed(2)}cqi)`,
  } as CSSProperties
  const text = lines.join('\n')
  return (
    <div className={cn('overprint', className)} style={style}>
      {above}
      <h1 ref={headRef} id={id} data-text={text} className="overprint-head">{text}</h1>
      <div className={cn(compact ? 'mt-5' : 'mt-10', 'overprint-body max-[60rem]:mt-6 max-[60rem]:flex max-[60rem]:flex-col max-[60rem]:gap-8')}>
        <div className="overprint-main min-w-0">{main}</div>
        <div className={cn('field overprint-side min-w-0', sideFirst && 'max-[60rem]:order-first')}>{side}</div>
      </div>
    </div>
  )
}
