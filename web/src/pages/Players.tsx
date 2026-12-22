import { type ReactNode, useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'react-router'
import { ArrowDown, ArrowUp, Search, SlidersHorizontal, X } from 'lucide-react'
import { usePlayers, useReference } from '@/api/hooks'
import type { MetricOption, Position } from '@/api/types'
import { PriceText } from '@/components/scout/MarketText'
import { PlayerCell } from '@/components/scout/PlayerCell'
import { RowActions } from '@/components/scout/RowActions'
import { Segments } from '@/components/scout/Segments'
import { StatValueText } from '@/components/scout/StatValueText'
import { EmptyState, ErrorState, LoadingRows } from '@/components/scout/states'
import { Button } from '@/components/ui/button'
import { formatNumber, formatPrice, GOALS_MINUS_XG } from '@/lib/format'
import { PER_90_DECIMALS, totalDecimals } from '@/lib/stat-groups'
import { useDocumentTitle } from '@/lib/title'
import { cn } from '@/lib/utils'
import { useMode } from '@/state/mode'
import { ClubPicker } from '@/pages/players/ClubPicker'
import { defaultOrder, type DirectoryState, hasFilters, PAGE_SIZE, readParams, toQuery, withoutFilters, writeParams } from '@/pages/players/params'
import { ColumnPicker, RangeFilters } from '@/pages/players/Popovers'

const POSITIONS: Position[] = ['GKP', 'DEF', 'MID', 'FWD']
const PLURAL: Record<Position, string> = { GKP: 'Goalkeepers', DEF: 'Defenders', MID: 'Midfielders', FWD: 'Forwards' }
const SEARCH_DELAY = 250

export function Players() {
  useDocumentTitle('Players')
  const [params, setParams] = useSearchParams()
  const state = readParams(params)
  const scout = useMode() === 'scout'
  const players = usePlayers(toQuery(state))
  const [filtersOpen, setFiltersOpen] = useState(false)
  const reference = useReference()

  /** Any filter change returns to page 1; typing replaces history, clicks push. */
  function update(change: Partial<DirectoryState>, replace = false) {
    setParams(writeParams({ ...state, page: 1, ...change }), { replace })
  }

  const clear = () => setParams(writeParams(withoutFilters(state)))
  const sortBy = (sort: string) =>
    update({ sort, order: sort === state.sort ? (state.order === 'asc' ? 'desc' : 'asc') : defaultOrder(sort) })

  const metrics = reference.data?.metrics ?? []
  const metric = (id: string): MetricOption => metrics.find((m) => m.metric_id === id) ?? { metric_id: id, label: id.replaceAll('_', ' '), unit: 'count', per_90: true }
  const per90 = state.basis === 'per_90'
  const clubName = (id: string) => reference.data?.clubs.find((c) => c.club_id === id)?.name ?? `Club ${id}`
  const chips = [
    ...(state.q.trim() ? [{ key: 'q', label: `Name contains “${state.q.trim()}”`, clear: () => update({ q: '' }) }] : []),
    ...state.positions.map((p) => ({ key: p, label: PLURAL[p], clear: () => update({ positions: state.positions.filter((x) => x !== p) }) })),
    ...state.clubs.map((c) => ({ key: `club-${c}`, label: clubName(c), clear: () => update({ clubs: state.clubs.filter((x) => x !== c) }) })),
    ...(state.minMinutes !== null ? [{ key: 'minutes', label: `${formatNumber(state.minMinutes)}+ minutes`, clear: () => update({ minMinutes: null }) }] : []),
    ...(state.ageMin !== null ? [{ key: 'age-min', label: `Aged ${state.ageMin} or over`, clear: () => update({ ageMin: null }) }] : []),
    ...(state.ageMax !== null ? [{ key: 'age-max', label: `Aged ${state.ageMax} or under`, clear: () => update({ ageMax: null }) }] : []),
    ...(state.priceMax !== null ? [{ key: 'price', label: `${formatPrice(state.priceMax)} or less`, clear: () => update({ priceMax: null }) }] : []),
    ...state.minimums.map((m) => ({
      key: `min-${m.metric}`, label: `${metric(m.metric).label}${per90 ? ' per 90' : ''}: ${m.value} or more`,
      clear: () => update({ minimums: state.minimums.filter((x) => x.metric !== m.metric) }),
    })),
    ...(state.includeInactive ? [{ key: 'inactive', label: 'Including players no longer listed', clear: () => update({ includeInactive: false }) }] : []),
  ]

  const filterCount = chips.length - (state.q.trim() ? 1 : 0)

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
          {scout && <RangeFilters state={state} metrics={metrics} onChange={update} />}
          {scout && <label className="flex h-9 cursor-pointer items-center gap-2 text-sm text-ink-2">
            <input
              type="checkbox"
              checked={state.includeInactive}
              onChange={(e) => update({ includeInactive: e.target.checked })}
              className="size-4 accent-primary"
            />
            Include players no longer listed
          </label>}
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
              <Button variant="link" size="sm" onClick={clear}>Clear all</Button>
            </li>
          </ul>
        )}
        {scout && <div className="flex flex-wrap items-center gap-3">
          <ColumnPicker state={state} metrics={metrics} onChange={update} />
          <Segments
            label="Statistics as"
            value={state.basis}
            onChange={(basis) => update({ basis })}
            options={[{ value: 'total', label: 'Season total' }, { value: 'per_90', label: 'Per 90' }]}
          />
        </div>}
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
            action={hasFilters(state) ? <Button onClick={clear}>Clear all filters</Button> : undefined}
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
            <table className="w-full border-collapse text-left" style={{ minWidth: `${46 + state.columns.length * 7}rem` }}>
              <caption className="sr-only">
                Players matching the filters, by {sortLabel(state, metric)}
              </caption>
              <thead>
                <tr className="border-b align-bottom text-sm text-muted-foreground">
                  <SortHeader id="name" state={state} onSort={sortBy} className="sticky left-0 z-10 bg-background">Player</SortHeader>
                  <SortHeader id="age" state={state} onSort={sortBy} right className="w-20">Age</SortHeader>
                  <SortHeader id="minutes" state={state} onSort={sortBy} right className="w-24">Minutes</SortHeader>
                  <SortHeader id="price" state={state} onSort={sortBy} right className="w-24">Price</SortHeader>
                  {state.columns.map((c) => (
                    <SortHeader key={c} id={c} state={state} onSort={sortBy} right className="w-32">
                      {metric(c).label}{per90 && ' per 90'}
                    </SortHeader>
                  ))}
                  <th scope="col" className="w-56 py-2 font-normal"><span className="sr-only">Actions</span></th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((player) => (
                  <tr key={player.player_id} className="group border-b">
                    <td className="sticky left-0 z-10 max-w-0 bg-background py-2.5 pr-6 transition-colors duration-120 group-hover:bg-card motion-reduce:transition-none max-[75rem]:max-w-56 max-[75rem]:min-w-40">
                      <PlayerCell player={player} />
                    </td>
                    <td className="py-2.5 pr-6 text-right"><StatValueText stat={player.age} /></td>
                    <td className="py-2.5 pr-6 text-right"><StatValueText stat={player.minutes} /></td>
                    <td className="py-2.5 pr-6 text-right"><PriceText stat={player.market.price} /></td>
                    {player.stats.map((s) => {
                      const value = per90 ? s.per_90 : s.total
                      const signed = s.metric_id === GOALS_MINUS_XG && (value.value ?? 0) > 0
                      return (
                        <td key={s.metric_id} className={cn('py-2.5 pr-6 text-right', s.metric_id === state.sort && 'font-medium')}>
                          {signed && '+'}
                          <StatValueText stat={value} decimals={per90 ? PER_90_DECIMALS : totalDecimals(metric(s.metric_id).unit)} />
                        </td>
                      )
                    })}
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

const PLAIN_LABEL: Record<string, string> = { name: 'name', age: 'age', minutes: 'minutes', price: 'price', selected_by: 'ownership' }

function sortLabel(state: DirectoryState, metric: (id: string) => MetricOption) {
  const what = PLAIN_LABEL[state.sort] ?? `${metric(state.sort).label}${state.basis === 'per_90' ? ' per 90' : ''}`
  if (state.sort === 'name') return state.order === 'asc' ? what : `${what}, Z to A`
  return `${what}, ${state.order === 'desc' ? 'highest' : 'lowest'} first`
}

/** A column heading that sorts: first click starts at the useful end, the next one turns it round. */
function SortHeader({ id, state, onSort, right = false, className, children }: {
  id: string
  state: DirectoryState
  onSort: (id: string) => void
  right?: boolean
  className?: string
  children: ReactNode
}) {
  const on = state.sort === id
  const Arrow = state.order === 'asc' ? ArrowUp : ArrowDown
  return (
    <th scope="col" aria-sort={on ? (state.order === 'asc' ? 'ascending' : 'descending') : undefined} className={cn('py-1 pr-6 font-normal', className)}>
      <button
        type="button"
        onClick={() => onSort(id)}
        className={cn(
          'flex min-h-8 w-full items-end gap-1 rounded-sm py-1 transition-colors duration-120 hover:text-foreground motion-reduce:transition-none pointer-coarse:min-h-11',
          right ? 'justify-end text-right' : 'text-left',
          on && 'text-foreground',
        )}
      >
        {on && <Arrow aria-hidden className="mb-0.5 size-3.5 shrink-0" />}
        <span>{children}</span>
      </button>
    </th>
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
