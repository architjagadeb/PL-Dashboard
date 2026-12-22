import { Link } from 'react-router'
import { usePercentiles } from '@/api/hooks'
import { StatValueText } from '@/components/scout/StatValueText'
import { Button } from '@/components/ui/button'
import { FAN_METRICS } from '@/lib/fan'
import { totalDecimals } from '@/lib/stat-groups'
import { plainSummary } from '@/lib/summary'
import { useProfile } from '@/pages/player/context'
import { PlayerCard } from '@/pages/player/PlayerCard'
import { SeasonStats } from '@/pages/player/SeasonStats'
import { useChooseMode, useMode } from '@/state/mode'

/** A player's first tab: every statistic for a scout, the season in short for a fan. */
export function PlayerIndex() {
  return useMode() === 'fan' ? <Overview /> : <SeasonStats />
}

function Overview() {
  const profile = useProfile()
  const chooseMode = useChooseMode()
  const { player } = profile
  // A bonus here, not the page: without percentiles the summary and card simply say less.
  const percentiles = usePercentiles(player.player_id).data
  const keeper = player.position === 'GKP'
  const stats = profile.season_stats.filter((s) => FAN_METRICS.has(s.metric_id)
    && (s.metric_id !== 'saves' || keeper) && !(keeper && s.metric_id.includes('goals') && s.metric_id !== 'goals_conceded'))

  return (
    <div className="grid grid-cols-[minmax(0,1fr)_22rem] items-start gap-16 max-[75rem]:gap-10 max-[60rem]:grid-cols-1">
      <div className="space-y-14">
        <section aria-labelledby="short-title">
          <h2 id="short-title" className="text-title">The season in short</h2>
          <div className="mt-4 max-w-prose space-y-3 text-xl leading-relaxed text-ink-2">
            {plainSummary(profile, percentiles).map((s) => <p key={s}>{s}</p>)}
          </div>
          <div className="mt-6 flex flex-wrap gap-2">
            <Button asChild>
              <Link to={`/next?star=${encodeURIComponent(player.player_id)}`}>Who’s the next {player.display_name}?</Link>
            </Button>
          </div>
        </section>
        <section aria-labelledby="numbers-title">
          <h2 id="numbers-title" className="text-title">The main numbers</h2>
          <dl className="mt-4 grid grid-cols-2 gap-x-10 max-[30rem]:grid-cols-1">
            {stats.map((s) => (
              <div key={s.metric_id} className="flex items-baseline justify-between gap-4 border-b py-3">
                <dt className="text-ink-2">{s.label}</dt>
                <dd className="text-2xl leading-tight font-semibold"><StatValueText stat={s.total} decimals={totalDecimals(s.unit)} /></dd>
              </div>
            ))}
          </dl>
          <Button variant="link" className="mt-3 px-0" onClick={() => chooseMode('scout')}>See every statistic in scout mode</Button>
        </section>
      </div>
      <PlayerCard profile={profile} percentiles={percentiles} />
    </div>
  )
}
