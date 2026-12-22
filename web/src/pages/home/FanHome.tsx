import { useRef } from 'react'
import { Link } from 'react-router'
import { useLeaders } from '@/api/hooks'
import { PitchDrawing } from '@/components/landing/PitchDrawing'
import { Button } from '@/components/ui/button'
import { formatRanked } from '@/lib/format'
import { usePageEnter, useStagger } from '@/lib/motion'
import { cn } from '@/lib/utils'
import { LeaderBoards } from '@/pages/home/LeaderBoards'
import { CARD, CONTAINER } from '@/pages/home/layout'
import { StarPicks } from '@/pages/next/StarPicks'
import { compareHref } from '@/state/compare'
import { mode } from '@/state/mode'

/** Home in fan mode: the finder first, then arguments to settle, then who is leading. */
export function FanHome() {
  const heroRef = useRef<HTMLDivElement>(null)
  const restRef = useRef<HTMLDivElement>(null)
  usePageEnter(heroRef)
  useStagger(restRef, '[data-stagger]')
  return (
    <>
      <section aria-labelledby="home-title" className="relative isolate -mt-16 overflow-hidden pt-16">
        <PitchDrawing />
        <div ref={heroRef} className={cn(CONTAINER, 'space-y-6 py-20 max-[60rem]:py-14')}>
          <h1 id="home-title" data-enter className="max-w-4xl text-hero font-medium">
            Who’s the next <span className="text-primary">big star</span>?
          </h1>
          <p data-enter className="max-w-xl text-lg text-ink-2">
            Pick a star, and see which young players put up the most similar numbers this season.
          </p>
          <div data-enter className="max-w-3xl"><StarPicks /></div>
        </div>
      </section>
      <div ref={restRef} className="space-y-20 pt-4 pb-24 max-[60rem]:space-y-16">
        <SettleIt />
        <LeaderBoards />
        <section aria-labelledby="scout-title" className={CONTAINER}>
          <div data-stagger className="flex flex-wrap items-center justify-between gap-4 border-t pt-8">
            <div>
              <h2 id="scout-title" className="text-section font-semibold">Want every number?</h2>
              <p className="mt-1 text-ink-2">Scout mode adds filters, percentiles, forecasts and a shortlist.</p>
            </div>
            <Button variant="outline" onClick={() => { mode.set('scout'); window.scrollTo(0, 0) }}>Switch to scout mode</Button>
          </div>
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
      <h2 id="settle-title" data-stagger className="text-title font-medium">Settle it</h2>
      <ul className="mt-6 grid grid-cols-3 gap-4 max-[60rem]:grid-cols-1">
        {DUELS.map((d) => <li key={d.metric} data-stagger><Duel {...d} /></li>)}
      </ul>
    </section>
  )
}

function Duel({ metric, word }: { metric: string; word: string }) {
  const { data } = useLeaders({ metric, basis: 'total', order: 'desc', position: [], limit: 5 })
  if (!data || data.items.length < 2) return <div aria-hidden className={cn(CARD, 'min-h-32')} />
  const [a, b] = data.items
  const figure = (i: typeof a) => formatRanked(i.value, data.metric, data.basis)
  return (
    <Link to={compareHref([a.player.player_id, b.player.player_id], 'total')} className={cn(CARD, 'min-h-32 justify-between gap-4')}>
      <span className="text-2xl leading-tight font-medium">{a.player.display_name} or {b.player.display_name}?</span>
      <span className="text-ink-2">{figure(a) === figure(b) ? `${figure(a)} ${word} each` : `${figure(a)} ${word} against ${figure(b)}`}</span>
    </Link>
  )
}
