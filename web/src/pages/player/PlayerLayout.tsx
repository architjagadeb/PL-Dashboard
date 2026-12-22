import { type ReactNode, useEffect, useRef } from 'react'
import { Link, NavLink, Outlet, useLocation, useParams } from 'react-router'
import { Bookmark, BookmarkCheck, Check, ChevronLeft, Plus } from 'lucide-react'
import { usePlayer } from '@/api/hooks'
import type { PlayerSummary, ProfileResponse } from '@/api/types'
import { OwnedText, PriceText } from '@/components/scout/MarketText'
import { StatValueText } from '@/components/scout/StatValueText'
import { ErrorState, LoadingProfile } from '@/components/scout/states'
import { Button } from '@/components/ui/button'
import { ApiError } from '@/api/client'
import { INACTIVE_LABEL, POSITION_LABEL } from '@/lib/labels'
import { useDocumentTitle } from '@/lib/title'
import { cn } from '@/lib/utils'
import { COMPARE_MAX, compareSelection, useCompareSelection } from '@/state/compare'
import { useMode } from '@/state/mode'
import { shortlist, useShortlist } from '@/state/shortlist'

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
        <LoadingProfile label="Loading player" />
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
          <ActionBar id={id} player={profile.data.player} />
          <Outlet context={profile.data} />
        </>
      )}
    </div>
  )
}

/**
 * Sticky under the navbar: the sections as URL tabs on the left, the two actions on the right. On
 * narrow screens the tabs scroll sideways, and the open one is brought into view. The Similar players tab is the bar's "Similar players" action.
 */
function ActionBar({ id, player }: { id: string; player: PlayerSummary }) {
  const base = `/players/${encodeURIComponent(id)}`
  const nav = useRef<HTMLElement>(null)
  const { pathname } = useLocation()
  const scout = useMode() === 'scout'
  useEffect(() => {
    const open = nav.current?.querySelector<HTMLElement>('[aria-current="page"]')
    if (nav.current && open) {
      nav.current.scrollLeft += open.getBoundingClientRect().left - nav.current.getBoundingClientRect().left - 24
    }
  }, [pathname])

  return (
    <div className="sticky top-16 z-30 flex items-center justify-between gap-3 border-b bg-background">
      <nav ref={nav} aria-label="Player sections" className="-mb-px min-w-0 overflow-x-auto [scrollbar-width:none]">
        <ul className="flex gap-6 max-[30rem]:gap-4">
          <li><Tab to={base} end>{scout ? 'Season statistics' : 'Overview'}</Tab></li>
          {/* A link to a scout tab still opens in fan mode, so its tab is there while it is open. */}
          {(scout || pathname.endsWith('/percentiles')) && <li><Tab to={`${base}/percentiles`}>Percentiles</Tab></li>}
          {(scout || pathname.endsWith('/trends')) && <li><Tab to={`${base}/trends`}>Trends</Tab></li>}
          {(scout || pathname.endsWith('/forecast')) && <li><Tab to={`${base}/forecast`}>Forecast</Tab></li>}
          <li><Tab to={`${base}/similar`}>Similar players</Tab></li>
        </ul>
      </nav>
      <ProfileActions player={player} />
    </div>
  )
}

function Tab({ to, end, children }: { to: string; end?: boolean; children: ReactNode }) {
  return (
    <NavLink
      to={to}
      end={end}
      className={({ isActive }) => cn(
        'flex h-14 items-center border-b-2 text-sm whitespace-nowrap -outline-offset-2 transition-colors duration-120 motion-reduce:transition-none',
        isActive ? 'border-primary text-foreground' : 'border-transparent text-muted-foreground hover:text-foreground',
      )}
    >
      {children}
    </NavLink>
  )
}

/**
 * Compare and Shortlist, as pressed toggles named like the directory rows ("Compare Tester"): the
 * visible word plus the player, so the name never changes and aria-pressed says whether it is on.
 * Under 48rem the buttons show their icons only.
 */
function ProfileActions({ player }: { player: PlayerSummary }) {
  const selection = useCompareSelection()
  const scout = useMode() === 'scout'
  const saved = useShortlist().some((e) => e.player_id === player.player_id)
  const chosen = selection.some((x) => x.player_id === player.player_id)
  const full = !chosen && selection.length >= COMPARE_MAX

  return (
    <div className="flex shrink-0 items-center gap-2">
      <Button
        variant={chosen ? 'secondary' : 'outline'}
        aria-pressed={chosen}
        aria-label={`Compare ${player.display_name}`}
        disabled={full}
        title={full ? `Up to ${COMPARE_MAX} players can be compared` : undefined}
        onClick={() => (chosen ? compareSelection.remove(player.player_id) : compareSelection.add(player))}
        className="max-[48rem]:size-11 max-[48rem]:px-0"
      >
        {chosen ? <Check aria-hidden /> : <Plus aria-hidden />}
        <ActionWords text="Compare" />
      </Button>
      {scout && <Button
        variant={saved ? 'secondary' : 'outline'}
        aria-pressed={saved}
        aria-label={`Shortlist ${player.display_name}`}
        onClick={() => (saved ? shortlist.remove(player.player_id) : shortlist.add(player.player_id))}
        className="max-[48rem]:size-11 max-[48rem]:px-0"
      >
        {saved ? <BookmarkCheck aria-hidden /> : <Bookmark aria-hidden />}
        <ActionWords text="Shortlist" />
      </Button>}
    </div>
  )
}

/** The visible word; the button's name (aria-label) adds the player's name. Hidden under 48rem. */
function ActionWords({ text }: { text: string }) {
  return <span className="max-[48rem]:hidden">{text}</span>
}

function PlayerHeader({ profile }: { profile: ProfileResponse }) {
  const { player, appearances, period, market } = profile
  const fullName = [player.first_name, player.last_name].filter(Boolean).join(' ')
  const minutes = player.minutes.state === 'recorded' ? player.minutes.value ?? 0 : null
  const season = period.to_gameweek ? `${period.season}, to gameweek ${period.to_gameweek}` : period.season
  const lowMinutes = minutes !== null && minutes > 0 && minutes < LOW_MINUTES
  const inactive = player.lifecycle_status === 'inactive'

  return (
    <header className="rounded-xl border bg-card p-8 max-[60rem]:p-5">
      <div className="flex flex-wrap items-end justify-between gap-x-8 gap-y-4">
        <div className="min-w-0">
          <h1 className="min-w-0 text-[clamp(2.25rem,1.5rem+2.6vw,3.75rem)] leading-none font-medium tracking-[-0.03em] [overflow-wrap:break-word]">
            {player.display_name}
          </h1>
          {fullName && fullName !== player.display_name && <p className="mt-2 text-lg text-ink-2">{fullName}</p>}
        </div>
        {(inactive || lowMinutes) && (
          <ul aria-label="Flags" className="flex flex-wrap gap-2">
            {lowMinutes && <li><WordChip>Under {LOW_MINUTES} minutes</WordChip></li>}
            {inactive && <li><WordChip>{INACTIVE_LABEL}</WordChip></li>}
          </ul>
        )}
      </div>
      <dl className="mt-8 grid grid-cols-4 gap-3 max-[60rem]:grid-cols-2">
        <Chip label="Club" large>{player.club.name}</Chip>
        <Chip label="Minutes" large><StatValueText stat={player.minutes} /></Chip>
        <Chip label="Appearances" large><StatValueText stat={appearances} /></Chip>
        <Chip label="Owned by" large><OwnedText stat={market.selected_by} /></Chip>
        <Chip label="Position">{POSITION_LABEL[player.position]}</Chip>
        <Chip label="Age"><StatValueText stat={player.age} /></Chip>
        <Chip label="Fantasy price"><PriceText stat={market.price} /></Chip>
        <Chip label="Season">{season}</Chip>
      </dl>
    </header>
  )
}

function Chip({ label, large = false, children }: { label: string; large?: boolean; children: ReactNode }) {
  return (
    <div className={cn('flex min-w-0 flex-col gap-2 rounded-lg bg-muted px-5 py-4')}>
      <dt className="text-sm text-muted-foreground">{label}</dt>
      <dd className={cn('min-w-0 tabular-nums', large ? 'text-2xl font-medium' : 'text-base')}>{children}</dd>
    </div>
  )
}

/** A status word as a chip: quiet, never a coloured dot. */
function WordChip({ children }: { children: ReactNode }) {
  return <span className="inline-flex h-8 items-center rounded-full border border-input px-3 text-sm text-ink-2">{children}</span>
}
