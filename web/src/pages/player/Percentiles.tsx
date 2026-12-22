import { useParams } from 'react-router'
import { ChartNoAxesColumn } from 'lucide-react'
import { usePercentiles } from '@/api/hooks'
import type { PercentileItem, PercentilesResponse } from '@/api/types'
import { NoticeList } from '@/components/scout/Notice'
import { PercentileChip, PercentileScale } from '@/components/scout/PercentileChip'
import { EmptyState, ErrorState, LoadingRows } from '@/components/scout/states'
import { formatNumber } from '@/lib/format'
import { POSITION_PLURAL } from '@/lib/labels'
import { groupStats, PER_90_DECIMALS } from '@/lib/stat-groups'
import { cn } from '@/lib/utils'
import { useProfile } from '@/pages/player/context'

/**
 * Where the player sits among players of the same position, one statistic at a time
 * (ML_PERCENTILES section 4): counts in words, the percentile on one dim-to-bright scale, and
 * nothing that adds statistics together or marks a value as good or bad.
 */
export function Percentiles() {
  const { id = '' } = useParams()
  const query = usePercentiles(id)
  if (query.isPending) return <LoadingRows rows={6} columns={2} label="Loading percentiles" />
  if (query.isError) return <ErrorState error={query.error} onRetry={() => query.refetch()} />
  const data = query.data
  if (data.status !== 'ok') {
    return (
      <EmptyState
        icon={ChartNoAxesColumn}
        title={data.status === 'unavailable' ? 'Percentiles are not available yet' : 'No percentiles for this player'}
      >
        {data.reason}
      </EmptyState>
    )
  }
  return <PercentileCards data={data} />
}

function PercentileCards({ data }: { data: PercentilesResponse }) {
  const { period } = useProfile()
  const group = POSITION_PLURAL[data.position]
  const others = (data.pool_size ?? 1) - 1
  return (
    <div className="space-y-6">
      <div className="space-y-2">
        <p className="max-w-prose">
          Compared with {others} other {group} with {data.min_minutes}+ minutes, {period.season}
          {data.model && ` to gameweek ${data.model.data_gameweek}`}.
        </p>
        <p className="max-w-prose text-sm text-muted-foreground">
          In each drawing, every line is one player, ordered from the lowest per-90 value on the left to the highest on
          the right. The tall lines are this player and anyone with the same value.
        </p>
        <PercentileScale />
      </div>
      <NoticeList notices={data.notices} className="rounded-lg border bg-card px-4 [&>p:first-child]:border-t-0" />
      <div className="columns-2 gap-4 max-[60rem]:columns-1">
        {groupStats(data.items).map(({ group: g, items }) => (
          <section
            key={g.id}
            aria-labelledby={`percentiles-${g.id}`}
            className="mb-4 break-inside-avoid rounded-xl border bg-card p-6 max-[60rem]:p-5"
          >
            <h2 id={`percentiles-${g.id}`} className="text-section font-semibold">{g.title}</h2>
            <ul className="mt-2">
              {items.map((item) => <Row key={item.metric_id} item={item} />)}
            </ul>
          </section>
        ))}
      </div>
      {data.withheld.length > 0 && (
        <section aria-labelledby="percentiles-withheld">
          <h2 id="percentiles-withheld" className="text-section font-semibold">Not given for {group}</h2>
          <ul className="mt-3 text-sm text-ink-2">
            {data.withheld.map((w) => <li key={w.metric_id} className="border-t py-2.5">{w.label}: {w.reason}.</li>)}
          </ul>
        </section>
      )}
    </div>
  )
}

function Row({ item }: { item: PercentileItem }) {
  return (
    <li className="border-t py-4 first:border-t-0">
      <div className="flex items-baseline justify-between gap-4">
        <h3 className="text-ink-2">{item.label}</h3>
        <p className="shrink-0 text-2xl leading-tight font-medium tabular-nums">
          {formatNumber(item.per_90, PER_90_DECIMALS)}
          <span className="text-sm font-normal text-muted-foreground"> per 90</span>
          {/* On zero the wording counts who else has none; a percentile would say less. */}
          {item.per_90 > 0 && <PercentileChip percentile={item.percentile} className="ml-3 align-middle" />}
        </p>
      </div>
      <PoolLines item={item} />
      <p className="mt-3 text-sm text-ink-2">{item.text}</p>
    </li>
  )
}

/** The pool as lines in order, this player's (and any tied) taller. Decoration: the text says it all. */
function PoolLines({ item }: { item: PercentileItem }) {
  return (
    <div aria-hidden data-testid="pool-lines" className="mt-3 flex h-7 items-end gap-0.5">
      {Array.from({ length: item.pool_size }, (_, i) => {
        const here = i >= item.lower && i <= item.lower + item.equal
        return (
          <span key={i} className="flex h-full min-w-0 flex-1 items-end justify-center">
            <span data-here={here || undefined} className={cn('w-0.5', here ? 'h-full bg-foreground' : 'h-3 bg-input')} />
          </span>
        )
      })}
    </div>
  )
}
