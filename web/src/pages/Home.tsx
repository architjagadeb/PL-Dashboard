import { type FormEvent, useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { Search } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { TextMorph } from '@/components/ui/text-morph'
import { usePrefersReducedMotion } from '@/lib/motion'
import type { Position } from '@/api/types'
import { ShortlistPreview } from '@/pages/home/ShortlistPreview'

const PHRASES = ['alternatives', 'profiles', 'comparisons']

const POSITIONS: { code: Position; label: string }[] = [
  { code: 'GKP', label: 'Goalkeepers' },
  { code: 'DEF', label: 'Defenders' },
  { code: 'MID', label: 'Midfielders' },
  { code: 'FWD', label: 'Forwards' },
]

export function Home() {
  const navigate = useNavigate()
  const reducedMotion = usePrefersReducedMotion()
  const [q, setQ] = useState('')

  function submit(event: FormEvent) {
    event.preventDefault()
    navigate(q.trim() ? `/players?q=${encodeURIComponent(q.trim())}` : '/players')
  }

  return (
    <section aria-labelledby="home-title" className="max-w-3xl space-y-8 py-12">
      <div className="space-y-3">
        <h1 id="home-title" className="text-display font-normal">
          Find statistical{' '}
          {reducedMotion ? (
            <span className="text-primary">{PHRASES[0]}</span>
          ) : (
            <TextMorph words={PHRASES} className="text-primary" />
          )}
        </h1>
        <p className="max-w-xl text-ink-2">
          Search this season&apos;s Premier League players, see who resembles them in the data, and compare them side
          by side.
        </p>
      </div>

      <form role="search" onSubmit={submit} className="flex max-w-xl gap-2">
        <label className="relative block flex-1">
          <span className="sr-only">Player name</span>
          <Search aria-hidden className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
          <input
            type="search"
            name="q"
            autoComplete="off"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Player name"
            className="h-9 w-full rounded-sm border border-input bg-card pl-9 pr-3 text-base text-foreground placeholder:text-muted-foreground focus-visible:outline-2 focus-visible:-outline-offset-1 focus-visible:outline-ring"
          />
        </label>
        <Button type="submit">Search</Button>
      </form>

      <nav aria-label="Browse by position">
        <p className="mb-2 text-sm text-muted-foreground">Or browse by position</p>
        <ul className="flex flex-wrap gap-2">
          {POSITIONS.map((p) => (
            <li key={p.code}>
              <Button asChild variant="outline">
                <Link to={`/players?position=${p.code}`}>{p.label}</Link>
              </Button>
            </li>
          ))}
        </ul>
      </nav>

      <ShortlistPreview />
    </section>
  )
}
