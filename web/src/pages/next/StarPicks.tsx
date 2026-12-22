import { Link, useNavigate } from 'react-router'
import { usePlayers } from '@/api/hooks'
import { AddPlayer } from '@/pages/compare/AddPlayer'
import { cn } from '@/lib/utils'
import { nextHref } from '@/pages/next/params'

// Price stands in for fame: it is the one number here that follows how big a name is.
const STARS = { sort: 'price', min_minutes: 900, position: ['DEF', 'MID', 'FWD'] as ('DEF' | 'MID' | 'FWD')[], limit: 6 }

/** A few big names, set as large as names: choosing one is the point of the page it is on. `quiet` once a star is chosen. */
export function StarNames({ skip, quiet = false }: { skip?: string; quiet?: boolean }) {
  const stars = usePlayers(STARS)
  return (
    <ul aria-label="Big names" className={quiet ? 'flex min-h-22 flex-wrap gap-x-6' : 'min-h-72'}>
      {stars.data?.items.filter((p) => p.player_id !== skip).map((p) => (
        <li key={p.player_id}>
          <Link
            to={nextHref(p.player_id)}
            className={cn('flex min-h-11 items-center py-0.5 decoration-2 underline-offset-6 hover:underline', quiet ? 'text-lg'
              : 'font-heading text-[clamp(1.75rem,1rem+1.9vw,2.75rem)] leading-tight font-bold tracking-[-0.035em]')}
          >
            {p.display_name}
          </Link>
        </li>
      ))}
    </ul>
  )
}

/** A search for anyone else. */
export function StarSearch({ skip, primary = false }: { skip?: string; primary?: boolean }) {
  const navigate = useNavigate()
  return <AddPlayer exclude={skip ? [skip] : []} label="Pick anyone" primary={primary} onAdd={(p) => navigate(nextHref(p.player_id))} />
}
