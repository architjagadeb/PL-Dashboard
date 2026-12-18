import { type FormEvent, type ReactNode, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { ArrowRight, Columns3, ListFilter, Search, UsersRound } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { TextMorph } from '@/components/ui/text-morph'
import { PitchDrawing } from '@/components/landing/PitchDrawing'
import { openPlayerSearch } from '@/lib/search'
import { usePageEnter, usePrefersReducedMotion, useStagger } from '@/lib/motion'
import type { Position } from '@/api/types'
import { DataStrip } from '@/pages/home/DataStrip'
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

const STEPS = [
  { title: 'Search a player', line: 'Find anyone in this season’s squads by name' },
  { title: 'See who resembles them', line: 'The closest players on per-90 numbers, with what matches and what differs' },
  { title: 'Compare side by side', line: 'Up to four players, statistic by statistic, with no verdict' },
]

export function Home() {
  const heroRef = useRef<HTMLDivElement>(null)
  const restRef = useRef<HTMLDivElement>(null)
  usePageEnter(heroRef)
  useStagger(restRef, '[data-stagger]')

  return (
    <>
      <section aria-labelledby="home-title" className="relative isolate -mt-16 overflow-hidden pt-16">
        <PitchDrawing />
        <div ref={heroRef} className={cn(CONTAINER, 'flex min-h-[calc(100svh-4rem)] items-center py-16')}>
          <Hero />
        </div>
      </section>
      <div ref={restRef} className="space-y-28 pb-24 max-[60rem]:space-y-20">
        <DataStrip />
        <Steps />
        <Features />
        <Positions />
        <div className={CONTAINER}>
          <ShortlistPreview />
        </div>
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
          See which Premier League players resemble each other in the data.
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

function Steps() {
  return (
    <section aria-labelledby="steps-title" className={CONTAINER}>
      <h2 id="steps-title" data-stagger className="text-title font-medium">Search, match, compare</h2>
      <ol className="mt-10 grid grid-cols-3 gap-6 max-[60rem]:grid-cols-1">
        {STEPS.map((step, i) => (
          <li key={step.title} data-stagger className="border-t pt-6">
            <span aria-hidden className="block text-5xl font-medium tabular-nums text-muted-foreground">{i + 1}</span>
            <h3 className="mt-6 text-section font-semibold">{step.title}</h3>
            <p className="mt-2 max-w-sm text-ink-2">{step.line}</p>
          </li>
        ))}
      </ol>
    </section>
  )
}

function Features() {
  return (
    <section aria-labelledby="features-title" className={CONTAINER}>
      <h2 id="features-title" data-stagger className="text-title font-medium">Three ways in</h2>
      <ul className="mt-10 grid grid-cols-3 gap-4 max-[60rem]:grid-cols-1">
        <li data-stagger>
          <Link to="/players" className={CARD}>
            <FeatureBody icon={<ListFilter aria-hidden />} title="Directory" line="Every player this season, filtered by position and club" />
          </Link>
        </li>
        <li data-stagger>
          <button type="button" onClick={() => openPlayerSearch('similar')} className={cn(CARD, 'w-full')}>
            <FeatureBody icon={<UsersRound aria-hidden />} title="Similar players" line="Pick a player and see who sits closest to them in the data" />
          </button>
        </li>
        <li data-stagger>
          <Link to="/compare" className={CARD}>
            <FeatureBody icon={<Columns3 aria-hidden />} title="Compare" line="Up to four players side by side, statistic by statistic" />
          </Link>
        </li>
      </ul>
    </section>
  )
}

function FeatureBody({ icon, title, line }: { icon: ReactNode; title: string; line: string }) {
  return (
    <>
      <span className="flex size-12 items-center justify-center rounded-full bg-muted text-ink-2 transition-colors duration-120 group-hover:bg-background [&_svg]:size-5">
        {icon}
      </span>
      <span className="mt-10 block text-section font-semibold">{title}</span>
      <span className="mt-2 block text-ink-2">{line}</span>
      <ArrowRight aria-hidden className="mt-8 size-5 self-end text-muted-foreground transition-transform duration-200 group-hover:translate-x-1 motion-reduce:transition-none" />
    </>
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
