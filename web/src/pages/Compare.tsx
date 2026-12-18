import { useEffect } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'
import { X } from 'lucide-react'
import { ApiError } from '@/api/client'
import { useComparison } from '@/api/hooks'
import type { ComparedMetric, ComparisonResponse, PlayerSummary, StatValue } from '@/api/types'
import { Notice } from '@/components/scout/Notice'
import { PlayerCell } from '@/components/scout/PlayerCell'
import { StatValueText } from '@/components/scout/StatValueText'
import { EmptyState, ErrorState, LoadingRows } from '@/components/scout/states'
import { Button } from '@/components/ui/button'
import { groupStats, NOT_PER_90, PER_90_DECIMALS, totalDecimals } from '@/lib/stat-groups'
import { useDocumentTitle } from '@/lib/title'
import { cn } from '@/lib/utils'
import { AddPlayer } from '@/pages/compare/AddPlayer'
import { COMPARE_MAX, COMPARE_MIN, compareHref, compareSelection, parseCompareIds, useCompareSelection } from '@/state/compare'

type View = 'per90' | 'total'

export function Compare() {
  useDocumentTitle('Compare')
  const { search } = useLocation()
  const navigate = useNavigate()
  const ids = parseCompareIds(search)
  const view: View = new URLSearchParams(search).get('view') === 'total' ? 'total' : 'per90'
  const ready = ids.length >= COMPARE_MIN
  const comparison = useComparison(ready ? ids : [])

  const go = (next: string[], nextView: View = view) =>
    navigate(next.length ? compareHref(next, nextView === 'total' ? 'total' : undefined) : '/compare', { replace: true })
  const add = (p: PlayerSummary) => {
    if (ids.length < COMPARE_MAX && !ids.includes(p.player_id)) go([...ids, p.player_id])
  }
  const remove = (id: string) => go(ids.filter((x) => x !== id))

  // Keep the tray's selection in step with the players being compared.
  const players = comparison.data?.players
  useEffect(() => {
    if (players) compareSelection.replace(players)
  }, [players])

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-title font-semibold">Compare</h1>
          {comparison.data && <p className="text-ink-2">{periodText(comparison.data)}</p>}
        </div>
        {ready && (
          <div role="group" aria-label="Values shown" className="flex gap-1 rounded-full border border-input p-0.5">
            {(['per90', 'total'] as const).map((v) => (
              <Button key={v} size="sm" variant={view === v ? 'secondary' : 'ghost'} aria-pressed={view === v} onClick={() => go(ids, v)}>
                {v === 'per90' ? 'Per 90' : 'Season total'}
              </Button>
            ))}
          </div>
        )}
      </header>

      {!ready ? (
        <Picking ids={ids} onAdd={add} onRemove={remove} />
      ) : comparison.isPending ? (
        <LoadingRows label="Loading comparison" rows={10} columns={ids.length + 1} />
      ) : comparison.isError ? (
        <CompareError error={comparison.error} onRemove={(unknown) => go(ids.filter((x) => !unknown.includes(x)))} onRetry={() => comparison.refetch()} />
      ) : (
        <Result data={comparison.data} view={view} onAdd={add} onRemove={remove} />
      )}
    </div>
  )
}

function periodText(data: ComparisonResponse) {
  const { season, to_gameweek } = data.period
  return to_gameweek ? `Season ${season}, to gameweek ${to_gameweek}` : `Season ${season}`
}

/** Fewer than two players: say what is needed, and offer the tray's players or a search. */
function Picking({ ids, onAdd, onRemove }: { ids: string[]; onAdd: (p: PlayerSummary) => void; onRemove: (id: string) => void }) {
  const tray = useCompareSelection()
  const navigate = useNavigate()
  const fromTray = tray.filter((x) => !ids.includes(x.player_id))
  const usable = ids.length === 0 && tray.length >= COMPARE_MIN
  return (
    <EmptyState
      title={ids.length === 1 ? 'Add at least one more player' : 'Choose 2 to 4 players to compare'}
      action={
        <div className="flex flex-wrap items-center gap-2">
          {usable && (
            <Button onClick={() => navigate(compareHref(tray.map((x) => x.player_id)), { replace: true })}>
              Compare {tray.map((x) => x.display_name).join(', ')}
            </Button>
          )}
          <AddPlayer exclude={ids} onAdd={onAdd} />
          {ids.length === 1 && (
            <Button variant="ghost" onClick={() => onRemove(ids[0])}>Start again</Button>
          )}
          {!usable && fromTray.length === 0 && (
            <Button asChild variant="link"><Link to="/players">Browse players</Link></Button>
          )}
        </div>
      }
    >
      Pick players here, from the player list, or from a player&apos;s similar players. Values are shown side by side;
      nothing is ranked or scored.
    </EmptyState>
  )
}

function CompareError({ error, onRemove, onRetry }: { error: unknown; onRemove: (ids: string[]) => void; onRetry: () => void }) {
  const unknown = error instanceof ApiError ? error.problem?.unknown_ids ?? [] : []
  if (unknown.length) {
    return (
      <EmptyState
        title={unknown.length === 1 ? 'One player was not found' : `${unknown.length} players were not found`}
        action={<Button variant="outline" onClick={() => onRemove(unknown)}>Remove them and compare the rest</Button>}
      >
        No player has the ID {unknown.join(', ')} in the current data.
      </EmptyState>
    )
  }
  return <ErrorState error={error} onRetry={onRetry} />
}

function Result({ data, view, onAdd, onRemove }: {
  data: ComparisonResponse
  view: View
  onAdd: (p: PlayerSummary) => void
  onRemove: (id: string) => void
}) {
  const players = data.players
  const names = Object.fromEntries(players.map((p) => [p.player_id, p.display_name]))
  const notes = [
    ...data.comparability.map((f) => ({
      key: f.code,
      text: f.code === 'different_position_groups' || f.player_ids.length === 0
        ? f.message
        : `${f.player_ids.map((id) => names[id] ?? id).join(', ')}: ${f.message}`,
    })),
    ...data.notices.map((n) => ({ key: n.code, text: n.message })),
  ]
  const groups = groupStats(data.metrics)
  const columns = players.length + 1

  return (
    <div className="space-y-6">
      <section aria-label="Notes on this comparison" className="border-b">
        {notes.map((n) => <Notice key={n.key}>{n.text}</Notice>)}
      </section>

      <div className="overflow-x-auto">
        <table className="w-full min-w-[44rem] border-collapse text-left">
          <caption className="sr-only">
            {view === 'per90' ? 'Per-90 values' : 'Season totals'} for {players.map((p) => p.display_name).join(', ')}
          </caption>
          <thead>
            <tr className="border-b align-bottom">
              <th scope="col" className="sticky left-0 w-64 bg-background py-3 pr-6 text-sm font-normal text-muted-foreground">
                <div className="flex flex-col items-start gap-2">
                  {players.length < COMPARE_MAX && <AddPlayer exclude={players.map((p) => p.player_id)} onAdd={onAdd} />}
                  Statistic
                </div>
              </th>
              {players.map((p) => (
                <th key={p.player_id} scope="col" className="py-3 pr-6 text-left font-normal">
                  <div className="flex items-start gap-2">
                    <PlayerCell player={p} className="flex-1" />
                    <Button variant="ghost" size="icon-sm" aria-label={`Remove ${p.display_name} from comparison`} onClick={() => onRemove(p.player_id)}>
                      <X aria-hidden />
                    </Button>
                  </div>
                </th>
              ))}
            </tr>
          </thead>
          {groups.map(({ group, items }) => (
            <tbody key={group.id}>
              <tr>
                <th scope="colgroup" colSpan={columns} className="pt-6 pb-2 text-left text-section font-semibold">
                  {group.title}
                  {group.note && <span className="block text-sm font-normal text-muted-foreground">{group.note}</span>}
                </th>
              </tr>
              {items.map((m) => <MetricRow key={m.metric_id} metric={m} view={view} />)}
            </tbody>
          ))}
        </table>
      </div>
    </div>
  )
}

/** One statistic across the players: values side by side, with neutral bars sized to the row's largest value. */
function MetricRow({ metric, view }: { metric: ComparedMetric; view: View }) {
  // Per 90 is not meaningful for minutes, so that row always shows the season total.
  const useTotal = view === 'total' || NOT_PER_90.has(metric.metric_id)
  const values: StatValue[] = metric.values.map((v) => (useTotal ? v.total : v.per_90))
  const decimals = useTotal ? totalDecimals(metric.unit) : PER_90_DECIMALS
  const figures = values.map((v) => (v.state === 'recorded' ? v.value : null))
  // Bars only when every value is a recorded, non-negative figure and at least one is above zero.
  const max = figures.every((x): x is number => x !== null && x >= 0) ? Math.max(...(figures as number[])) : 0
  const label = NOT_PER_90.has(metric.metric_id) && view === 'per90' ? `${metric.label} (season total)` : metric.label

  return (
    <tr className="border-b">
      <th scope="row" className="sticky left-0 bg-background py-2.5 pr-6 font-normal text-ink-2">{label}</th>
      {values.map((v, i) => (
        <td key={metric.values[i].player_id} className="py-2.5 pr-6">
          <div className="flex items-center gap-3">
            <StatValueText stat={v} decimals={decimals} unit={useTotal ? metric.unit : undefined} className="w-20 shrink-0 text-right" />
            {max > 0 && (
              <span aria-hidden className="h-1.5 w-full max-w-32 rounded-sm bg-muted">
                <span className={cn('block h-full rounded-sm bg-bar')} style={{ width: `${((figures[i] as number) / max) * 100}%` }} />
              </span>
            )}
          </div>
        </td>
      ))}
    </tr>
  )
}
