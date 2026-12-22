import { Link } from 'react-router'
import { useLeaders } from '@/api/hooks'
import { Overprint } from '@/components/scout/Overprint'
import { Button } from '@/components/ui/button'
import { formatRanked } from '@/lib/format'
import { LeaderBoards } from '@/pages/home/LeaderBoards'
import { CONTAINER } from '@/pages/home/layout'
import { StarNames, StarSearch } from '@/pages/next/StarPicks'
import { compareHref } from '@/state/compare'
import { accountsOn } from '@/lib/accounts'
import { useChooseMode } from '@/state/mode'

/** Home in fan mode: the finder first, then arguments to settle, then who is leading. */
export function FanHome() {
  const chooseMode = useChooseMode()
  return (
    <>
      <section aria-labelledby="home-title" className={CONTAINER}>
        <Overprint
          id="home-title"
          className="pt-10 min-[60rem]:pb-10"
          lines={['Who’s the next', 'big star?']}
          max={11.5}
          sideFirst
          side={<StarNames />}
          main={(
            <>
              <p className="max-w-md text-lg text-ink-2">
                Pick a star, and see which young players put up the most similar numbers this season.
              </p>
              <div className="mt-6"><StarSearch primary /></div>
            </>
          )}
        />
      </section>
      <div className="space-y-32 pt-24 pb-28 max-[60rem]:space-y-20 max-[60rem]:pt-16">
        <SettleIt />
        <LeaderBoards />
        <section aria-labelledby="scout-title" className={CONTAINER}>
          <h2 id="scout-title" className="text-title">Want every number?</h2>
          <p className="mt-3 text-lg text-ink-2">
            Scout mode adds filters, percentiles, forecasts and a shortlist.{accountsOn() && ' It needs a free account.'}
          </p>
          <Button variant="outline" className="mt-6" onClick={() => { chooseMode('scout'); window.scrollTo(0, 0) }}>Switch to scout mode</Button>
        </section>
      </div>
    </>
  )
}

const DUELS = [
  { metric: 'goals_scored', word: 'goals' },
  { metric: 'assists', word: 'assists' },
  { metric: 'tackles', word: 'tackles' },
]

/** The top two for a statistic, as a question the comparison answers. */
function SettleIt() {
  return (
    <section aria-labelledby="settle-title" className={CONTAINER}>
      <h2 id="settle-title" className="text-title">Settle it</h2>
      <ul className="mt-6 divide-y">
        {DUELS.map((d) => <li key={d.metric}><Duel {...d} /></li>)}
      </ul>
    </section>
  )
}

function Duel({ metric, word }: { metric: string; word: string }) {
  const { data } = useLeaders({ metric, basis: 'total', order: 'desc', position: [], limit: 5 })
  if (!data || data.items.length < 2) return <div aria-hidden className="min-h-28" />
  const [a, b] = data.items
  const figure = (i: typeof a) => formatRanked(i.value, data.metric, data.basis)
  return (
    <Link
      to={compareHref([a.player.player_id, b.player.player_id], 'total')}
      className="flex min-h-28 items-baseline justify-between gap-x-10 gap-y-2 py-7 max-[60rem]:flex-col max-[60rem]:py-6 [&>span:first-child]:hover:text-mark"
    >
      <span className="font-heading text-[clamp(2rem,1.2rem+2.6vw,3.75rem)] leading-none font-bold tracking-[-0.045em] transition-colors duration-120 motion-reduce:transition-none">{a.player.display_name} or {b.player.display_name}?</span>
      <span className="shrink-0 text-lg text-ink-2 tabular-nums">{figure(a) === figure(b) ? `${figure(a)} ${word} each` : `${figure(a)} ${word} against ${figure(b)}`}</span>
    </Link>
  )
}
