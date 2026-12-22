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
    <div className="space-y-6">
      <header>
        <h1 className="text-title font-semibold">Leaders</h1>
        <p className="mt-1 text-ink-2" aria-live="polite">{data ? describeBoard(data) : ' '}</p>
      </header>

      <section aria-label="Leaderboard settings" className="flex flex-wrap items-center gap-x-4 gap-y-3">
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
        <div role="group" aria-label="Position" className="flex flex-wrap gap-1">
          {POSITIONS.map(({ code, label }) => {
            const on = state.positions.includes(code)
            return (
              <Button
                key={code}
                variant={on ? 'secondary' : 'ghost'}
                aria-pressed={on}
                onClick={() => update({ positions: on ? state.positions.filter((p) => p !== code) : [...state.positions, code] })}
              >
                {label}
              </Button>
            )
          })}
        </div>
      </section>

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

function Board({ data, faded }: { data: LeadersResponse; faded: boolean }) {
  const { metric, basis } = data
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
        <tbody>
          {data.items.map((item) => (
            <tr key={item.player.player_id} className="border-b">
              <td className="py-2.5 pr-4 text-right tabular-nums text-muted-foreground">{item.place}</td>
              <td className="py-2.5 pr-6"><PlayerCell player={item.player} /></td>
              <td className="py-2.5 pr-6">
                <div className="flex items-center gap-4">
                  <span className="w-16 shrink-0 text-right text-lg font-medium tabular-nums">{formatRanked(item.value, metric, basis)}</span>
                  <span aria-hidden className="h-1.5 w-full rounded-sm bg-muted">
                    <span
                      className={cn('block h-full rounded-sm', item.place === 1 ? 'bg-foreground' : 'bg-bar')}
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
