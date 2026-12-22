import { Link, useNavigate } from 'react-router'
import { usePlayers } from '@/api/hooks'
import { Button } from '@/components/ui/button'
import { AddPlayer } from '@/pages/compare/AddPlayer'
import { nextHref } from '@/pages/next/params'

// Price stands in for fame: it is the one number here that follows how big a name is.
const STARS = { sort: 'price', min_minutes: 900, position: ['DEF', 'MID', 'FWD'] as ('DEF' | 'MID' | 'FWD')[], limit: 6 }

/** A few big names, and a search for anyone else. */
export function StarPicks({ skip }: { skip?: string }) {
  const navigate = useNavigate()
  const stars = usePlayers(STARS)
  return (
    <div className="flex flex-wrap items-center gap-2">
      {stars.data && (
        <ul aria-label="Big names" className="contents">
          {stars.data.items.filter((p) => p.player_id !== skip).map((p) => (
            <li key={p.player_id}>
              <Button asChild variant="outline"><Link to={nextHref(p.player_id)}>{p.display_name}</Link></Button>
            </li>
          ))}
        </ul>
      )}
      <AddPlayer exclude={skip ? [skip] : []} label="Pick anyone" onAdd={(p) => navigate(nextHref(p.player_id))} />
    </div>
  )
}
