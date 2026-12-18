import { useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router'
import { Search, SlidersHorizontal, X } from 'lucide-react'
import { usePlayers, useReference } from '@/api/hooks'
import type { Position } from '@/api/types'
import { PlayerCell } from '@/components/scout/PlayerCell'
import { RowActions } from '@/components/scout/RowActions'
import { StatValueText } from '@/components/scout/StatValueText'
import { EmptyState, ErrorState, LoadingRows } from '@/components/scout/states'
import { Button } from '@/components/ui/button'
import { formatNumber } from '@/lib/format'
import { useDocumentTitle } from '@/lib/title'
import { cn } from '@/lib/utils'
import { ClubPicker } from '@/pages/players/ClubPicker'
import { type DirectoryState, hasFilters, PAGE_SIZE, readParams, toQuery, writeParams } from '@/pages/players/params'

const POSITIONS: Position[] = ['GKP', 'DEF', 'MID', 'FWD']
const PLURAL: Record<Position, string> = { GKP: 'Goalkeepers', DEF: 'Defenders', MID: 'Midfielders', FWD: 'Forwards' }
const SEARCH_DELAY = 250

export function Players() {
  useDocumentTitle('Players')
  const [params, setParams] = useSearchParams()
  const state = readParams(params)
  const players = usePlayers(toQuery(state))
  const [filtersOpen, setFiltersOpen] = useState(false)
  const filterCount = state.positions.length + state.clubs.length + (state.includeInactive ? 1 : 0)
  const reference = useReference()

  /** Any filter change returns to page 1; typing replaces history, clicks push. */
  function update(change: Partial<DirectoryState>, replace = false) {
    setParams(writeParams({ ...state, page: 1, ...change }), { replace })
  }

  const clubName = (id: string) => reference.data?.clubs.find((c) => c.club_id === id)?.name ?? `Club ${id}`
  const chips = [
    ...(state.q.trim() ? [{ key: 'q', label: `Name contains “${state.q.trim()}”`, clear: () => update({ q: '' }) }] : []),
    ...state.positions.map((p) => ({ key: p, label: PLURAL[p], clear: () => update({ positions: state.positions.filter((x) => x !== p) }) })),
    ...state.clubs.map((c) => ({ key: `club-${c}`, label: clubName(c), clear: () => update({ clubs: state.clubs.filter((x) => x !== c) }) })),
    ...(state.includeInactive ? [{ key: 'inactive', label: 'Including players no longer listed', clear: () => update({ includeInactive: false }) }] : []),
  ]

  const data = players.data
  const first = data && data.items.length ? (state.page - 1) * PAGE_SIZE + 1 : 0
  const last = data ? first + data.items.length - 1 : 0
  const pages = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <h1 className="text-title font-semibold">Players</h1>
        <p className="text-sm text-muted-foreground" aria-live="polite">
          {data && data.items.length > 0 && (
            <>Showing <span className="tabular-nums">{formatNumber(first)}</span> to{' '}
              <span className="tabular-nums">{formatNumber(last)}</span> of{' '}
              <span className="tabular-nums">{formatNumber(data.total)}</span> players</>
          )}
        </p>
      </header>

      <section aria-label="Filters" className="space-y-3">
        <div className="flex flex-wrap items-center gap-3">
          <NameSearch value={state.q} onChange={(q) => update({ q }, true)} />
          <Button
            variant="outline"
            className="min-[60rem]:hidden"
            aria-expanded={filtersOpen}
            aria-controls="directory-filters"
            onClick={() => setFiltersOpen((o) => !o)}
          >
            <SlidersHorizontal aria-hidden />
            {filterCount ? `Filters, ${filterCount}` : 'Filters'}
          </Button>
          <div id="directory-filters" className={cn('contents', !filtersOpen && 'max-[60rem]:hidden')}>
          <div role="group" aria-label="Position" className="flex flex-wrap gap-1">
            {POSITIONS.map((p) => {
              const on = state.positions.includes(p)
              return (
                <Button
                  key={p}
                  variant={on ? 'secondary' : 'ghost'}
                  aria-pressed={on}
                  title={PLURAL[p]}
                  onClick={() => update({ positions: on ? state.positions.filter((x) => x !== p) : [...state.positions, p] })}
                >
                  {PLURAL[p]}
                </Button>
              )
            })}
          </div>
          <ClubPicker
            clubs={reference.data?.clubs ?? []}
            selected={state.clubs}
            onChange={(clubs) => update({ clubs })}
            disabled={reference.isPending}
            unavailable={reference.isError}
          />
          <label className="flex h-9 cursor-pointer items-center gap-2 text-sm text-ink-2">
            <input
              type="checkbox"
              checked={state.includeInactive}
              onChange={(e) => update({ includeInactive: e.target.checked })}
              className="size-4 accent-primary"
            />
            Include players no longer listed
          </label>
          </div>
        </div>
        {state.q.trim() && !state.includeInactive && (
          <p className="text-sm text-muted-foreground">Name searches also find players no longer listed.</p>
        )}
        {chips.length > 0 && (
          <ul aria-label="Active filters" className="flex flex-wrap items-center gap-2">
            {chips.map((chip) => (
              <li key={chip.key} className="flex h-8 items-center gap-1 rounded-full bg-muted pl-3 pr-1 text-sm">
                {chip.label}
                <button
                  type="button"
                  aria-label={`Remove filter: ${chip.label}`}
                  onClick={chip.clear}
                  className="relative grid size-6 place-items-center rounded-full text-muted-foreground transition-colors duration-120 hover:bg-input hover:text-foreground motion-reduce:transition-none after:absolute after:-inset-2 after:content-['']"
                >
                  <X aria-hidden className="size-3.5" />
                </button>
              </li>
            ))}
            <li>
              <Button variant="link" size="sm" onClick={() => setParams(new URLSearchParams())}>Clear all</Button>
            </li>
          </ul>
        )}
      </section>

      {players.isPending ? (
        <LoadingRows label="Loading players" columns={4} />
      ) : players.isError ? (
        <ErrorState error={players.error} onRetry={() => players.refetch()} />
      ) : data && data.items.length === 0 ? (
        data.empty_reason?.code === 'offset_beyond_results' ? (
          <EmptyState figure="loupe" title="This page is past the end of the results" action={<Button onClick={() => update({})}>Go to the first page</Button>}>
            {data.empty_reason.message}
          </EmptyState>
        ) : (
          <EmptyState
            figure="loupe"
            title="No players match"
            action={hasFilters(state) ? <Button onClick={() => setParams(new URLSearchParams())}>Clear all filters</Button> : undefined}
          >
            {hasFilters(state) ? 'Try a shorter name or fewer filters.' : 'There are no players in the current dataset.'}
          </EmptyState>
        )
      ) : data ? (
        <>
          <div
            aria-busy={players.isFetching}
            className={cn('relative overflow-x-auto transition-opacity duration-220 motion-reduce:transition-none', players.isPlaceholderData && 'opacity-60')}
          >
            <table className="w-full min-w-[44rem] border-collapse text-left">
              <caption className="sr-only">Players matching the filters, by name</caption>
              <thead>
                <tr className="border-b text-sm text-muted-foreground">
                  <th scope="col" className="sticky left-0 z-10 bg-background py-2 pr-6 font-normal">Player</th>
                  <th scope="col" className="w-24 py-2 pr-6 text-right font-normal">Age</th>
                  <th scope="col" className="w-32 py-2 pr-6 text-right font-normal">Minutes</th>
                  <th scope="col" className="w-64 py-2 font-normal"><span className="sr-only">Actions</span></th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((player) => (
                  <tr key={player.player_id} className="group border-b">
                    <td className="sticky left-0 z-10 max-w-0 bg-background py-2.5 pr-6 transition-colors duration-120 group-hover:bg-card motion-reduce:transition-none max-[60rem]:max-w-56 max-[60rem]:min-w-48">
                      <PlayerCell player={player} />
                    </td>
                    <td className="py-2.5 pr-6 text-right"><StatValueText stat={player.age} /></td>
                    <td className="py-2.5 pr-6 text-right"><StatValueText stat={player.minutes} /></td>
                    <td className="py-2.5"><RowActions player={player} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {data.excluded_missing_count > 0 && (
            <p className="text-sm text-muted-foreground">
              {formatNumber(data.excluded_missing_count)} players are not shown because a filtered value is missing.
            </p>
          )}
          {pages > 1 && (
            <nav aria-label="Pages" className="flex items-center justify-between gap-4">
              <Button variant="outline" disabled={state.page <= 1} onClick={() => setParams(writeParams({ ...state, page: state.page - 1 }))}>
                Previous
              </Button>
              <p className="text-sm text-muted-foreground">
                Page <span className="tabular-nums">{state.page}</span> of <span className="tabular-nums">{pages}</span>
              </p>
              <Button variant="outline" disabled={state.page >= pages} onClick={() => setParams(writeParams({ ...state, page: state.page + 1 }))}>
                Next
              </Button>
            </nav>
          )}
        </>
      ) : null}
    </div>
  )
}

/** Name search that updates the URL after a short pause, and follows the URL when it changes elsewhere. */
function NameSearch({ value, onChange }: { value: string; onChange: (q: string) => void }) {
  const [text, setText] = useState(value)
  const [synced, setSynced] = useState(value)
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined)

  // The URL changed outside this field (header search, Clear all): show it. Adjusting state during render.
  if (value !== synced) {
    setSynced(value)
    if (value.trim() !== text.trim()) setText(value)
  }

  useEffect(() => () => clearTimeout(timer.current), [])

  function change(next: string) {
    setText(next)
    clearTimeout(timer.current)
    timer.current = setTimeout(() => {
      if (next.trim() !== value.trim()) onChange(next)
    }, SEARCH_DELAY)
  }

  return (
    <label className="relative block w-full max-w-xs">
      <span className="sr-only">Search by name</span>
      <Search aria-hidden className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
      <input
        type="search"
        autoComplete="off"
        maxLength={100}
        value={text}
        onChange={(e) => change(e.target.value)}
        placeholder="Search by name"
        className="h-9 w-full rounded-sm border border-input bg-card pl-9 pr-3 text-sm text-foreground placeholder:text-muted-foreground focus-visible:outline-2 focus-visible:-outline-offset-1 focus-visible:outline-ring"
      />
    </label>
  )
}
