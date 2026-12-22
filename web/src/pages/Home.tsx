import { type FormEvent, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { Search } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { TextMorph } from '@/components/ui/text-morph'
import { PitchDrawing } from '@/components/landing/PitchDrawing'
import { openPlayerSearch } from '@/lib/search'
import { usePageEnter, usePrefersReducedMotion, useStagger } from '@/lib/motion'
import type { Position } from '@/api/types'
import { useMode } from '@/state/mode'
import { DataStrip } from '@/pages/home/DataStrip'
import { FanHome } from '@/pages/home/FanHome'
import { LeaderBoards } from '@/pages/home/LeaderBoards'
import { CARD, CONTAINER } from '@/pages/home/layout'
import { PositionZone } from '@/pages/home/PositionZone'
import { ShortlistPreview } from '@/pages/home/ShortlistPreview'
import { cn } from '@/lib/utils'

const PHRASES = ['alternatives', 'profiles', 'comparisons']

const POSITIONS: { code: Position; label: string }[] = [
  { code: 'GKP', label: 'Goalkeepers' },
  { code: 'DEF', label: 'Defenders' },
  { code: 'MID', label: 'Midfielders' },
  { code: 'FWD', label: 'Forwards' },
]

/** The landing page: the same leaderboards, with the finder in front for fans and the search for scouts. */
export function Home() {
  return useMode() === 'fan' ? <FanHome /> : <ScoutHome />
}

function ScoutHome() {
  const heroRef = useRef<HTMLDivElement>(null)
  const restRef = useRef<HTMLDivElement>(null)
  usePageEnter(heroRef)
  useStagger(restRef, '[data-stagger]')

  return (
    <>
      <section aria-labelledby="home-title" className="relative isolate -mt-16 overflow-hidden pt-16">
        <PitchDrawing />
        <div ref={heroRef} className={cn(CONTAINER, 'flex items-center py-20 max-[60rem]:py-14')}>
          <Hero />
        </div>
      </section>
      <div ref={restRef} className="space-y-20 pt-4 pb-24 max-[60rem]:space-y-16">
        <LeaderBoards />
        <Positions />
        <div className={CONTAINER}>
          <ShortlistPreview />
        </div>
        <DataStrip />
      </div>
    </>
  )
}

function Hero() {
  const navigate = useNavigate()
  const reducedMotion = usePrefersReducedMotion()
  const [q, setQ] = useState('')

  function submit(event: FormEvent) {
    event.preventDefault()
    navigate(q.trim() ? `/players?q=${encodeURIComponent(q.trim())}` : '/players')
  }

  return (
    <div className="w-full max-w-3xl min-w-0 space-y-8">
      <div className="space-y-5">
        <h1 id="home-title" data-enter className="min-w-0 text-hero font-medium [overflow-wrap:break-word]">
          Find statistical{' '}
          {reducedMotion ? (
            <span className="text-primary">{PHRASES[0]}</span>
          ) : (
            <TextMorph words={PHRASES} className="text-primary" />
          )}
        </h1>
        <p data-enter className="max-w-xl text-lg text-ink-2">
          Who leads, who is in form, and which Premier League players resemble each other.
        </p>
      </div>

      <form data-enter role="search" onSubmit={submit} className="flex max-w-2xl gap-2 max-[30rem]:flex-col">
        <label className="relative block flex-1">
          <span className="sr-only">Player name</span>
          <Search aria-hidden className="pointer-events-none absolute left-4 top-1/2 size-5 -translate-y-1/2 text-muted-foreground" />
          <input
            type="search"
            name="q"
            autoComplete="off"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Player name"
            className="h-13 w-full rounded-full border border-input bg-card pl-12 pr-5 text-lg text-foreground placeholder:text-muted-foreground focus-visible:outline-2 focus-visible:-outline-offset-1 focus-visible:outline-ring"
          />
        </label>
        <Button type="submit" variant="secondary" className="h-13 px-7 text-base pointer-coarse:h-13">Search</Button>
      </form>

      <div data-enter className="flex flex-wrap gap-3">
        <Button asChild className="h-12 px-6 text-base pointer-coarse:h-12">
          <Link to="/players">Browse players</Link>
        </Button>
        <Button variant="outline" className="h-12 px-6 text-base pointer-coarse:h-12" onClick={() => openPlayerSearch('similar')}>
          Find similar players
        </Button>
      </div>
    </div>
  )
}

function Positions() {
  return (
    <nav aria-labelledby="positions-title" className={CONTAINER}>
      <h2 id="positions-title" data-stagger className="text-title font-medium">Browse by position</h2>
      <ul className="mt-10 grid grid-cols-4 gap-4 max-[60rem]:grid-cols-2">
        {POSITIONS.map((p) => (
          <li key={p.code} data-stagger>
            <Link to={`/players?position=${p.code}`} className={cn(CARD, 'gap-6 p-5')}>
              <PositionZone position={p.code} />
              <span className="text-section font-semibold">{p.label}</span>
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  )
}
