import { useRef } from 'react'
import { Clock, Ellipsis, Goal, Hand, type LucideIcon, Shield, Sigma, SquareStack } from 'lucide-react'
import type { SeasonStat } from '@/api/types'
import { NoticeList } from '@/components/scout/Notice'
import { StatValueText } from '@/components/scout/StatValueText'
import { EmptyState } from '@/components/scout/states'
import { useStagger } from '@/lib/motion'
import { groupStats, NOT_PER_90, PER_90_DECIMALS, totalDecimals } from '@/lib/stat-groups'
import { useProfile } from '@/pages/player/context'

const GROUP_ICON: Record<string, LucideIcon> = {
  'playing-time': Clock,
  attacking: Goal,
  defending: Shield,
  goalkeeping: Hand,
  discipline: SquareStack,
  fpl: Sigma,
}

/**
 * All of the player's season statistics as cards, one per group, with the API's notices above
 * them. Cards flow into columns (masonry), so groups of different lengths leave no holes.
 */
export function SeasonStats() {
  const profile = useProfile()
  const groups = groupStats(profile.season_stats)
  const gridRef = useRef<HTMLDivElement>(null)
  useStagger(gridRef, '[data-stagger]', profile.player.player_id)

  return (
    <div className="space-y-6">
      <NoticeList
        notices={profile.notices}
        omit={['percentiles_not_available']} // they have their own tab
        className="rounded-lg border bg-card px-4 [&>p:first-child]:border-t-0"
      />
      {groups.length === 0 ? (
        <EmptyState figure="plot" title="No season statistics yet">The data has no season statistics for this player.</EmptyState>
      ) : (
        <div ref={gridRef} className="columns-3 gap-4 max-[75rem]:columns-2 max-[48rem]:columns-1">
          {groups.map(({ group, items }) => {
            const Icon = GROUP_ICON[group.id] ?? Ellipsis
            return (
              <section
                key={group.id}
                data-stagger
                aria-labelledby={`group-${group.id}`}
                className="mb-4 break-inside-avoid rounded-xl border bg-card p-6 max-[60rem]:p-5"
              >
                <div className="flex items-center gap-3">
                  <span className="flex size-10 shrink-0 items-center justify-center rounded-full bg-muted text-ink-2">
                    <Icon aria-hidden className="size-5" />
                  </span>
                  <h2 id={`group-${group.id}`} className="text-section font-semibold">{group.title}</h2>
                </div>
                {group.note && <p className="mt-3 text-sm text-muted-foreground">{group.note}</p>}
                <StatRows items={items} caption={group.title} />
              </section>
            )
          })}
        </div>
      )}
    </div>
  )
}

/**
 * A table (statistic, season total, per 90) drawn as rows: the per-90 value large, the season
 * total small under it. Roles are stated outright, since the rows are laid out as grids.
 */
function StatRows({ items, caption }: { items: SeasonStat[]; caption: string }) {
  return (
    <table role="table" className="mt-4 block w-full text-left">
      <caption className="sr-only">{caption}: season total and per 90 minutes</caption>
      <thead role="rowgroup" className="block">
        <tr role="row" className="grid grid-cols-[minmax(0,1fr)_auto] gap-x-4 border-b pb-2 text-xs leading-4 font-normal text-muted-foreground">
          <th role="columnheader" scope="col" className="row-span-2 self-end text-left font-normal">Statistic</th>
          <th role="columnheader" scope="col" className="col-start-2 row-start-2 text-right font-normal">Season total</th>
          <th role="columnheader" scope="col" className="col-start-2 row-start-1 text-right font-normal">Per 90</th>
        </tr>
      </thead>
      <tbody role="rowgroup" className="block">
        {items.map((stat) => (
          <tr
            key={stat.metric_id}
            role="row"
            className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 border-t py-3 first:border-t-0"
          >
            <th role="rowheader" scope="row" className="row-span-2 text-left font-normal text-ink-2">{stat.label}</th>
            <td role="cell" className="col-start-2 row-start-2 text-right text-sm text-muted-foreground">
              <StatValueText stat={stat.total} decimals={totalDecimals(stat.unit)} unit={stat.unit} />
            </td>
            <td role="cell" className="col-start-2 row-start-1 text-right text-2xl leading-tight font-medium">
              <StatValueText
                stat={stat.per_90}
                decimals={PER_90_DECIMALS}
                reason={NOT_PER_90.has(stat.metric_id) ? 'Not applicable' : undefined}
                animate
              />
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
