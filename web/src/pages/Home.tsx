import { Link } from 'react-router'
import { TextMorph } from '@/components/ui/text-morph'
import type { Position } from '@/api/types'

const POSITIONS: { code: Position; label: string }[] = [
  { code: 'GKP', label: 'Goalkeepers' },
  { code: 'DEF', label: 'Defenders' },
  { code: 'MID', label: 'Midfielders' },
  { code: 'FWD', label: 'Forwards' },
]

export function Home() {
  return (
    <section aria-labelledby="home-title" className="space-y-10 py-10">
      <div className="space-y-3">
        <h1 id="home-title" className="font-heading text-4xl font-semibold tracking-tight">
          Find statistical{' '}
          <TextMorph words={['alternatives', 'profiles', 'comparisons']} className="text-primary" />
        </h1>
        <p className="max-w-xl text-muted-foreground">
          Search Premier League players, see who resembles them in this season&apos;s data, and compare them side by
          side. Every result shows its limits.
        </p>
      </div>
      <nav aria-label="Browse by position" className="flex flex-wrap gap-2">
        {POSITIONS.map((p) => (
          <Link
            key={p.code}
            to={`/players?position=${p.code}`}
            className="rounded-md border px-4 py-2 text-sm transition-colors hover:bg-muted"
          >
            {p.label}
          </Link>
        ))}
      </nav>
    </section>
  )
}
