import type { SeasonStat } from '@/api/types'
import { NoticeList } from '@/components/scout/Notice'
import { StatValueText } from '@/components/scout/StatValueText'
import { groupStats, NOT_PER_90, PER_90_DECIMALS, totalDecimals } from '@/lib/stat-groups'
import { useProfile } from '@/pages/player/context'

/** All of the player's season statistics, grouped, with the API's notices above them. */
export function SeasonStats() {
  const profile = useProfile()
  const groups = groupStats(profile.season_stats)

  return (
    <div className="space-y-8">
      <NoticeList notices={profile.notices} />
      {groups.length === 0 ? (
        <p className="text-ink-2">No season statistics are available for this player.</p>
      ) : (
        <div className="grid gap-x-12 gap-y-10 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
          {groups.map(({ group, items }) => (
            <section key={group.id} aria-labelledby={`group-${group.id}`}>
              <h2 id={`group-${group.id}`} className="text-section font-semibold">{group.title}</h2>
              {group.note && <p className="mt-1 text-sm text-muted-foreground">{group.note}</p>}
              <StatTable items={items} caption={group.title} />
            </section>
          ))}
        </div>
      )}
    </div>
  )
}

function StatTable({ items, caption }: { items: SeasonStat[]; caption: string }) {
  return (
    <table className="mt-3 w-full border-collapse text-left">
      <caption className="sr-only">{caption}: season total and per 90 minutes</caption>
      <thead>
        <tr className="border-b text-sm text-muted-foreground">
          <th scope="col" className="py-2 pr-4 font-normal">Statistic</th>
          <th scope="col" className="w-32 py-2 pr-4 text-right font-normal">Season total</th>
          <th scope="col" className="w-28 py-2 text-right font-normal">Per 90</th>
        </tr>
      </thead>
      <tbody>
        {items.map((stat) => (
          <tr key={stat.metric_id} className="border-b">
            <th scope="row" className="py-2.5 pr-4 font-normal text-ink-2">{stat.label}</th>
            <td className="py-2.5 pr-4 text-right">
              <StatValueText stat={stat.total} decimals={totalDecimals(stat.unit)} unit={stat.unit} />
            </td>
            <td className="py-2.5 text-right">
              <StatValueText
                stat={stat.per_90}
                decimals={PER_90_DECIMALS}
                reason={NOT_PER_90.has(stat.metric_id) ? 'Not applicable' : undefined}
              />
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}
