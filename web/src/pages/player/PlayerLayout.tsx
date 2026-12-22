import { type ReactNode, useEffect, useRef } from 'react'
import { Link, NavLink, Outlet, useLocation, useParams } from 'react-router'
import { Bookmark, BookmarkCheck, Check, ChevronLeft, Plus } from 'lucide-react'
import { usePercentiles, usePlayer } from '@/api/hooks'
import type { PlayerSummary, ProfileResponse } from '@/api/types'
import { Flag } from '@/components/scout/Flag'
import { OwnedText, PriceText } from '@/components/scout/MarketText'
import { Overprint } from '@/components/scout/Overprint'
import { StatValueText } from '@/components/scout/StatValueText'
import { ErrorState, LoadingProfile } from '@/components/scout/states'
import { Button } from '@/components/ui/button'
import { ApiError } from '@/api/client'
import { headline } from '@/lib/card'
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
    <div className="space-y-8">
      {!profile.data && <BackLink />}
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
        'flex h-14 items-center border-b-3 text-sm whitespace-nowrap -outline-offset-2 transition-colors duration-120 motion-reduce:transition-none',
        isActive ? 'border-mark font-medium text-foreground' : 'border-transparent text-muted-foreground hover:text-foreground',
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

/** Name across the field, the facts on paper, and the player's one headline figure on the blue. */
function PlayerHeader({ profile }: { profile: ProfileResponse }) {
  const { player, appearances, period, market } = profile
  // A scout is here for the tab underneath, so the header is shorter.
  const scout = useMode() === 'scout'
  // The figure waits for the percentiles; if they fail, the season total stands in.
  const percentiles = usePercentiles(player.player_id)
  const figure = percentiles.isPending ? null : headline(profile, percentiles.data)
  const fullName = [player.first_name, player.last_name].filter(Boolean).join(' ')
  const minutes = player.minutes.state === 'recorded' ? player.minutes.value ?? 0 : null
  const season = period.to_gameweek ? `${period.season}, to gameweek ${period.to_gameweek}` : period.season
  const lowMinutes = minutes !== null && minutes > 0 && minutes < LOW_MINUTES
  const inactive = player.lifecycle_status === 'inactive'

  return (
    <header>
      <Overprint
        className="-mt-10 pt-4"
        lines={[player.display_name]}
        max={scout ? 10 : undefined}
        compact={scout}
        above={<BackLink />}
        main={(
          <div className="min-[60rem]:pb-10">
            {fullName && fullName !== player.display_name && <p className="text-lg text-ink-2">{fullName}</p>}
            {(inactive || lowMinutes) && (
              <ul aria-label="Flags" className="mt-3 flex flex-wrap gap-2">
                {lowMinutes && <li><Flag>Under {LOW_MINUTES} minutes</Flag></li>}
                {inactive && <li><Flag>{INACTIVE_LABEL}</Flag></li>}
              </ul>
            )}
            <dl className={cn('flex flex-wrap gap-x-8 gap-y-4', scout ? 'mt-5' : 'mt-8')}>
              <Fact label="Club" large>{player.club.name}</Fact>
              <Fact label="Minutes" large><StatValueText stat={player.minutes} /></Fact>
              <Fact label="Appearances" large><StatValueText stat={appearances} /></Fact>
              <Fact label="Owned by" large><OwnedText stat={market.selected_by} /></Fact>
              <div className="basis-full max-[30rem]:hidden" aria-hidden />
              <Fact label="Position">{POSITION_LABEL[player.position]}</Fact>
              <Fact label="Age"><StatValueText stat={player.age} /></Fact>
              <Fact label="Fantasy price"><PriceText stat={market.price} /></Fact>
              <Fact label="Season">{season}</Fact>
            </dl>
          </div>
        )}
        side={(
          <div className="flex h-full min-h-56 flex-col justify-end min-[60rem]:pb-10">
            {figure && (
              <p>
                <span className="block font-heading text-figure font-bold tabular-nums">{figure.value}</span>
                <span className="mt-5 block text-xl font-semibold">{figure.label}</span>
                <span className="mt-1 block max-w-sm text-ink-2">{figure.note}</span>
              </p>
            )}
          </div>
        )}
      />
    </header>
  )
}

function Fact({ label, large = false, children }: { label: string; large?: boolean; children: ReactNode }) {
  return (
    <div className="min-w-0">
      <dt className="text-sm text-muted-foreground">{label}</dt>
      <dd className={cn('min-w-0 tabular-nums', large ? 'text-2xl font-semibold' : 'text-base')}>{children}</dd>
    </div>
  )
}

function BackLink() {
  return (
    <Button asChild variant="link" size="sm" className="mb-6">
      <Link to="/players"><ChevronLeft aria-hidden />Players</Link>
    </Button>
  )
}
