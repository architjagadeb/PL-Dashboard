import { useRef } from 'react'
import { useSearchParams } from 'react-router'
import { useLeaders, useReference } from '@/api/hooks'
import type { LeadersResponse, Position } from '@/api/types'
import { MetricSelect } from '@/components/scout/MetricSelect'
import { NumberField } from '@/components/scout/NumberField'
import { PlayerCell } from '@/components/scout/PlayerCell'
import { RowActions } from '@/components/scout/RowActions'
import { Segments } from '@/components/scout/Segments'
import { EmptyState, ErrorState, LoadingRows } from '@/components/scout/states'
import { Button } from '@/components/ui/button'
import { formatNumber, formatRanked } from '@/lib/format'
import { useMoveRows, useSwap } from '@/lib/motion'
import { NOT_PER_90 } from '@/lib/stat-groups'
import { useDocumentTitle } from '@/lib/title'
import { cn } from '@/lib/utils'
import { useMode } from '@/state/mode'
import { leadersQuery, type LeadersState, readLeaders, writeLeaders } from '@/pages/leaders/params'

const LIMIT = 50
const POSITIONS: { code: Position; label: string }[] = [
  { code: 'GKP', label: 'Goalkeepers' }, { code: 'DEF', label: 'Defenders' },
  { code: 'MID', label: 'Midfielders' }, { code: 'FWD', label: 'Forwards' },
]

/** One statistic, everyone in order. The statistic, its basis and the period are always on screen. */
export function Leaders() {
  useDocumentTitle('Leaders')
  const [params, setParams] = useSearchParams()
  const state = readLeaders(params)
  const scout = useMode() === 'scout'
  const reference = useReference()
  const board = useLeaders(leadersQuery(state, LIMIT))
  const update = (change: Partial<LeadersState>) => setParams(writeLeaders({ ...state, ...change }))
  const data = board.data

  return (
    <div className="space-y-8">
      <div className="-mt-10 grid grid-cols-[minmax(0,1fr)_minmax(0,26rem)] gap-x-12 max-[60rem]:grid-cols-1 max-[60rem]:gap-y-8">
      <div className="pt-10 pb-8 max-[60rem]:pb-0">
      <header>
        <h1 className="text-title">Leaders</h1>
        <p className="mt-2 min-h-12 text-ink-2" aria-live="polite">{data ? describeBoard(data) : ' '}</p>
      </header>

      <section aria-label="Leaderboard settings" className="mt-6 flex flex-wrap items-center gap-x-4 gap-y-3">
        <MetricSelect
          label="Statistic"
          metrics={reference.data?.metrics ?? []}
          value={state.metric}
          onChange={(metric) => update({ metric, basis: NOT_PER_90.has(metric) ? 'total' : state.basis })}
          className="w-80 max-[30rem]:w-full"
        />
        <Segments
          label="Values shown"
          value={state.basis}
          onChange={(basis) => update({ basis, minMinutes: null })}
          options={[{ value: 'total', label: 'Total' }, { value: 'per_90', label: 'Per 90', disabled: NOT_PER_90.has(state.metric) }]}
        />
        <Segments
          label="Period"
          value={state.recent ? 'recent' : 'season'}
          onChange={(v) => update({ recent: v === 'recent', minMinutes: null })}
          options={[{ value: 'season', label: 'Season' }, { value: 'recent', label: 'Last 5 gameweeks' }]}
        />
        {scout && <Segments
          label="Order"
          value={state.order}
          onChange={(order) => update({ order })}
          options={[{ value: 'desc', label: 'Highest first' }, { value: 'asc', label: 'Lowest first' }]}
        />}
        {scout && <NumberField
          label="Minimum minutes"
          value={state.minMinutes}
          onChange={(minMinutes) => update({ minMinutes })}
          max={9999}
          step={90}
          placeholder={data ? String(data.min_minutes) : ''}
        />}
        <div role="group" aria-label="Position" className="flex w-fit flex-wrap bg-muted">
          {POSITIONS.map(({ code, label }) => {
            const on = state.positions.includes(code)
            return (
              <Button
                key={code}
                variant="ghost"
                className={on ? 'text-foreground' : undefined}
                aria-pressed={on}
                onClick={() => update({ positions: on ? state.positions.filter((p) => p !== code) : [...state.positions, code] })}
              >
                {label}
              </Button>
            )
          })}
        </div>
      </section>
      </div>
      <div className="field field-right flex min-h-72 flex-col justify-end p-8 pr-0 max-[60rem]:-mx-6 max-[60rem]:min-h-52 max-[60rem]:p-6">
        {data && data.items.length > 0 && <First data={data} />}
      </div>
      </div>

      {board.isPending ? (
        <LoadingRows label="Loading leaders" rows={10} columns={4} />
      ) : board.isError ? (
        <ErrorState error={board.error} onRetry={() => board.refetch()} />
      ) : board.data.items.length === 0 ? (
        <EmptyState
          figure="loupe"
          title="Nobody to rank"
          action={<Button onClick={() => update({ positions: [], minMinutes: 0 })}>Any position, any minutes</Button>}
        >
          No player fits these settings with a value to rank.
        </EmptyState>
      ) : (
        <Board data={board.data} faded={board.isPlaceholderData} />
      )}
    </div>
  )
}

function describeBoard({ metric, basis, period, min_minutes, ranked, items }: LeadersResponse) {
  const when = period.kind === 'gameweek_range'
    ? `gameweeks ${period.from_gameweek} to ${period.to_gameweek}`
    : `${period.season}${period.to_gameweek ? ` to gameweek ${period.to_gameweek}` : ''}`
  const floor = min_minutes > 0 ? `, ${formatNumber(min_minutes)}+ minutes` : ''
  const shown = ranked > items.length ? `First ${items.length} of ${formatNumber(ranked)} players.` : `${ranked} ${ranked === 1 ? 'player' : 'players'}.`
  return `${metric.label}${basis === 'per_90' ? ' per 90' : ''}, ${when}${floor}. ${shown}`
}

/** Whoever is in first place, on the field. Up to three who are level are all named; more are counted. */
function First({ data }: { data: LeadersResponse }) {
  const ref = useRef<HTMLParagraphElement>(null)
  const first = data.items.filter((i) => i.place === data.items[0].place)
  const names = first.length > 3 ? `${first.length === data.items.length ? 'At least ' : ''}${first.length} players level`
    : first.map((i) => i.player.display_name).join(', ')
  const value = formatRanked(data.items[0].value, data.metric, data.basis)
  useSwap(ref, `${value} ${names}`)
  return (
    <p ref={ref}>
      <span className="block font-heading text-figure font-bold tabular-nums">{value}</span>
      <span className="mt-4 block font-heading text-title font-bold wrap-anywhere">{names}</span>
      <span className="mt-1 block text-ink-2">{data.metric.label}{data.basis === 'per_90' && ' per 90'}</span>
    </p>
  )
}

function Board({ data, faded }: { data: LeadersResponse; faded: boolean }) {
  const { metric, basis } = data
  const body = useRef<HTMLTableSectionElement>(null)
  useMoveRows(body, data)
  const heading = `${metric.label}${basis === 'per_90' ? ' per 90' : ''}`
  const top = Math.max(...data.items.map((i) => Math.abs(i.value.value ?? 0)))
  return (
    <div className={cn('relative overflow-x-auto transition-opacity duration-220 motion-reduce:transition-none', faded && 'opacity-60')}>
      <table className="w-full min-w-[46rem] border-collapse text-left">
        <caption className="sr-only">Players in order of {heading}</caption>
        <thead>
          <tr className="border-b text-sm text-muted-foreground">
            <th scope="col" className="w-14 py-2 pr-4 text-right font-normal">Place</th>
            <th scope="col" className="py-2 pr-6 font-normal">Player</th>
            <th scope="col" className="w-80 py-2 pr-6 font-normal">{heading}</th>
            <th scope="col" className="w-24 py-2 pr-6 text-right font-normal">Minutes</th>
            <th scope="col" className="w-56 py-2 font-normal"><span className="sr-only">Actions</span></th>
          </tr>
        </thead>
        <tbody ref={body}>
          {data.items.map((item) => (
            <tr key={item.player.player_id} data-row={item.player.player_id} className="border-b">
              <td className="py-2.5 pr-4 text-right tabular-nums text-muted-foreground">{item.place}</td>
              <td className="py-2.5 pr-6"><PlayerCell player={item.player} /></td>
              <td className="py-2.5 pr-6">
                <div className="flex items-center gap-4">
                  <span className="w-16 shrink-0 text-right text-lg font-semibold tabular-nums">{formatRanked(item.value, metric, basis)}</span>
                  <span aria-hidden className="h-3 w-full">
                    <span
                      data-bar
                      className={cn('block h-full', item.place === 1 ? 'bg-field' : 'bg-scale-3')}
                      style={{ width: `${top > 0 ? (Math.abs(item.value.value ?? 0) / top) * 100 : 0}%` }}
                    />
                  </span>
                </div>
              </td>
              <td className="py-2.5 pr-6 text-right tabular-nums">{formatNumber(item.minutes)}</td>
              <td className="py-2.5"><RowActions player={item.player} /></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
