import { type FormEvent, useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { Search } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { openPlayerSearch } from '@/lib/search'
import type { Position } from '@/api/types'
import { useMode } from '@/state/mode'
import { DataStrip } from '@/pages/home/DataStrip'
import { FanHome } from '@/pages/home/FanHome'
import { LeaderBoards } from '@/pages/home/LeaderBoards'
import { CONTAINER } from '@/pages/home/layout'
import { PositionZone } from '@/pages/home/PositionZone'
import { ShortlistPreview } from '@/pages/home/ShortlistPreview'
import { cn } from '@/lib/utils'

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
  return (
    <>
      <section aria-labelledby="home-title" className={cn(CONTAINER, 'pt-16 pb-20 max-[60rem]:pt-10 max-[60rem]:pb-14')}>
        <Hero />
      </section>
      <div className="space-y-28 pb-28 max-[60rem]:space-y-20">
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
  const [q, setQ] = useState('')

  function submit(event: FormEvent) {
    event.preventDefault()
    navigate(q.trim() ? `/players?q=${encodeURIComponent(q.trim())}` : '/players')
  }

  return (
    <div className="grid grid-cols-[minmax(0,7fr)_minmax(0,5fr)] items-end gap-x-16 gap-y-8 max-[60rem]:grid-cols-1">
      <div>
        <h1 id="home-title" className="max-w-[12ch] text-[clamp(3rem,1.6rem+4.6vw,6rem)] leading-[0.92] tracking-[-0.045em]">Find statistical alternatives</h1>
        <p className="mt-6 max-w-lg text-lg text-ink-2">
          Who leads, who is in form, and which Premier League players resemble each other.
        </p>
      </div>
      <div className="space-y-5">
        <form role="search" onSubmit={submit} className="flex max-[30rem]:flex-col">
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
              className="h-13 w-full border-b border-input bg-muted pl-12 pr-5 text-lg text-foreground placeholder:text-muted-foreground focus-visible:outline-2 focus-visible:-outline-offset-1 focus-visible:outline-ring"
            />
          </label>
          <Button type="submit" className="h-13 px-7 text-base pointer-coarse:h-13">Search</Button>
        </form>
        <div className="flex flex-wrap gap-3">
          <Button asChild variant="outline" className="h-11 px-5 text-base">
            <Link to="/players">Browse players</Link>
          </Button>
          <Button variant="outline" className="h-11 px-5 text-base" onClick={() => openPlayerSearch('similar')}>
            Find similar players
          </Button>
        </div>
      </div>
    </div>
  )
}

function Positions() {
  return (
    <nav aria-labelledby="positions-title" className={CONTAINER}>
      <h2 id="positions-title" className="text-title">Browse by position</h2>
      <ul className="mt-8 grid grid-cols-4 gap-8 max-[60rem]:grid-cols-2 max-[60rem]:gap-5">
        {POSITIONS.map((p) => (
          <li key={p.code}>
            <Link to={`/players?position=${p.code}`} className="group block">
              <PositionZone position={p.code} />
              <span className="mt-3 block font-heading text-section font-bold underline-offset-4 group-hover:underline">{p.label}</span>
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  )
}
