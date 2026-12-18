import { Link, NavLink, Outlet, useParams } from 'react-router'
import { ChevronLeft } from 'lucide-react'
import { usePlayer } from '@/api/hooks'
import type { ProfileResponse } from '@/api/types'
import { Flag } from '@/components/scout/Flag'
import { RowActions } from '@/components/scout/RowActions'
import { StatValueText } from '@/components/scout/StatValueText'
import { ErrorState, LoadingRows } from '@/components/scout/states'
import { Button } from '@/components/ui/button'
import { ApiError } from '@/api/client'
import { INACTIVE_LABEL, POSITION_LABEL } from '@/lib/labels'
import { useDocumentTitle } from '@/lib/title'
import { cn } from '@/lib/utils'

const LOW_MINUTES = 900

/** Shared header and tabs for a player's pages; each tab is its own URL. */
export function PlayerLayout() {
  const { id = '' } = useParams()
  const profile = usePlayer(id)
  useDocumentTitle(profile.data?.player.display_name ?? (profile.isError ? 'Player' : null))

  return (
    <div className="space-y-6">
      <Button asChild variant="link" size="sm">
        <Link to="/players"><ChevronLeft aria-hidden />Players</Link>
      </Button>
      {profile.isPending ? (
        <LoadingRows label="Loading player" rows={6} columns={3} />
      ) : profile.isError ? (
        <>
          <ErrorState error={profile.error} onRetry={() => profile.refetch()} />
          {profile.error instanceof ApiError && profile.error.code === 'player_not_found' && (
            <Button asChild variant="outline"><Link to="/players">Back to the player list</Link></Button>
          )}
        </>
      ) : (
        <>
          <PlayerHeader profile={profile.data} />
          <nav aria-label="Player sections" className="border-b">
            <ul className="flex gap-6">
              <li><Tab to={`/players/${encodeURIComponent(id)}`} end>Season statistics</Tab></li>
              <li><Tab to={`/players/${encodeURIComponent(id)}/similar`}>Similar players</Tab></li>
            </ul>
          </nav>
          <Outlet context={profile.data} />
        </>
      )}
    </div>
  )
}

function Tab({ to, end, children }: { to: string; end?: boolean; children: React.ReactNode }) {
  return (
    <NavLink
      to={to}
      end={end}
      className={({ isActive }) => cn(
        '-mb-px block rounded-t-sm border-b-2 py-2.5 text-sm transition-colors duration-120 motion-reduce:transition-none',
        isActive ? 'border-primary text-foreground' : 'border-transparent text-muted-foreground hover:text-foreground',
      )}
    >
      {children}
    </NavLink>
  )
}

function PlayerHeader({ profile }: { profile: ProfileResponse }) {
  const { player, appearances, period } = profile
  const fullName = [player.first_name, player.last_name].filter(Boolean).join(' ')
  const minutes = player.minutes.state === 'recorded' ? player.minutes.value ?? 0 : null
  const season = period.to_gameweek ? `${period.season}, to gameweek ${period.to_gameweek}` : period.season

  return (
    <header className="flex flex-wrap items-start justify-between gap-6">
      <div className="min-w-0 space-y-3">
        <div>
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-title font-semibold">{player.display_name}</h1>
            {player.lifecycle_status === 'inactive' && <Flag>{INACTIVE_LABEL}</Flag>}
            {minutes !== null && minutes > 0 && minutes < LOW_MINUTES && <Flag>Under {LOW_MINUTES} minutes</Flag>}
          </div>
          {fullName && fullName !== player.display_name && <p className="text-ink-2">{fullName}</p>}
        </div>
        <dl className="flex flex-wrap gap-x-8 gap-y-2 text-sm">
          <Fact label="Club">{player.club.name}</Fact>
          <Fact label="Position">{POSITION_LABEL[player.position]}</Fact>
          <Fact label="Age"><StatValueText stat={player.age} /></Fact>
          <Fact label="Minutes"><StatValueText stat={player.minutes} /></Fact>
          <Fact label="Appearances"><StatValueText stat={appearances} /></Fact>
          <Fact label="Season">{season}</Fact>
        </dl>
      </div>
      <RowActions player={player} />
    </header>
  )
}

function Fact({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="text-base text-foreground">{children}</dd>
    </div>
  )
}
