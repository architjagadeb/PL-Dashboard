import { useEffect } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'
import { X } from 'lucide-react'
import { ApiError } from '@/api/client'
import { useComparison } from '@/api/hooks'
import type { ComparedMetric, ComparisonResponse, PlayerSummary, StatValue } from '@/api/types'
import { Flag } from '@/components/scout/Flag'
import { Notice } from '@/components/scout/Notice'
import { PercentileChip } from '@/components/scout/PercentileChip'
import { Segments } from '@/components/scout/Segments'
import { StatValueText } from '@/components/scout/StatValueText'
import { EmptyState, ErrorState, LoadingRows } from '@/components/scout/states'
import { Button } from '@/components/ui/button'
import { INACTIVE_LABEL, POSITION_LABEL } from '@/lib/labels'
import { groupStats, NOT_PER_90, PER_90_DECIMALS, totalDecimals } from '@/lib/stat-groups'
import { useDocumentTitle } from '@/lib/title'
import { cn } from '@/lib/utils'
import { FAN_METRICS } from '@/lib/fan'
import { useChooseMode, useMode } from '@/state/mode'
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
          <h1 className="text-title">Compare</h1>
          {comparison.data && <p className="mt-2 text-ink-2">{periodText(comparison.data)}</p>}
        </div>
        {ready && (
          <Segments
            label="Values shown"
            value={view}
            onChange={(v) => go(ids, v)}
            options={[{ value: 'per90', label: 'Per 90' }, { value: 'total', label: 'Season total' }]}
          />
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

/** A player as a column's head: the name large, then club and position. */
function PlayerHead({ player }: { player: PlayerSummary }) {
  return (
    <div className="min-w-0">
      <Link
        to={`/players/${encodeURIComponent(player.player_id)}`}
        className="font-heading text-[1.75rem] leading-none font-bold tracking-[-0.035em] wrap-anywhere underline-offset-4 hover:underline"
      >
        {player.display_name}
      </Link>
      <p className="mt-2 flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
        {player.club.name}, {POSITION_LABEL[player.position].toLowerCase()}
        {player.lifecycle_status === 'inactive' && <Flag>{INACTIVE_LABEL}</Flag>}
      </p>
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
      figure="basket"
      title={ids.length === 1 ? 'Add at least one more player' : 'Choose 2 to 4 players to compare'}
      action={
        <div className="flex flex-wrap items-center gap-2">
          {usable && (
            <Button onClick={() => navigate(compareHref(tray.map((x) => x.player_id)), { replace: true })}>
              Compare {tray.map((x) => x.display_name).join(', ')}
            </Button>
          )}
          <AddPlayer exclude={ids} onAdd={onAdd} primary={!usable} />
          {ids.length === 1 && (
            <Button variant="ghost" onClick={() => onRemove(ids[0])}>Start again</Button>
          )}
          {!usable && fromTray.length === 0 && (
            <Button asChild variant="link"><Link to="/players">Browse players</Link></Button>
          )}
        </div>
      }
    >
      See who leads on each statistic, side by side.
    </EmptyState>
  )
}

function CompareError({ error, onRemove, onRetry }: { error: unknown; onRemove: (ids: string[]) => void; onRetry: () => void }) {
  const unknown = error instanceof ApiError ? error.problem?.unknown_ids ?? [] : []
  if (unknown.length) {
    return (
      <EmptyState
        figure="query"
        title={unknown.length === 1 ? 'One player was not found' : `${unknown.length} players were not found`}
        action={<Button onClick={() => onRemove(unknown)}>Remove them and compare the rest</Button>}
      >
        No player has the ID {unknown.join(', ')} in the current data.
      </EmptyState>
    )
  }
  return <ErrorState error={error} onRetry={onRetry} />
}

function Result({ data: all, view, onAdd, onRemove }: {
  data: ComparisonResponse
  view: View
  onAdd: (p: PlayerSummary) => void
  onRemove: (id: string) => void
}) {
  const fan = useMode() === 'fan'
  const chooseMode = useChooseMode()
  // Fan mode compares on the main statistics only, and leaves out rows where nobody has any.
  const data = fan
    ? { ...all, metrics: all.metrics.filter((m) => FAN_METRICS.has(m.metric_id) && m.values.some((v) => v.total.value !== 0)) }
    : all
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
      {fan && <Leads data={data} view={view} fan />}
      <section aria-label="Notes on this comparison" className="bg-muted px-4 [&>p:first-child]:border-t-0">
        {notes.map((n) => <Notice key={n.key}>{n.text}</Notice>)}
      </section>

      {!fan && <Leads data={data} view={view} />}

      <div className="relative overflow-x-auto">
        <table className="w-full min-w-[44rem] border-collapse text-left">
          <caption className="sr-only">
            {view === 'per90' ? 'Per-90 values' : 'Season totals'} for {players.map((p) => p.display_name).join(', ')}
          </caption>
          <thead>
            <tr className="border-b border-foreground align-bottom">
              <th scope="col" className="sticky left-0 w-64 bg-background py-3 pr-6 text-sm font-normal text-muted-foreground">
                <div className="flex flex-col items-start gap-2">
                  {players.length < COMPARE_MAX && <AddPlayer exclude={players.map((p) => p.player_id)} onAdd={onAdd} />}
                  Statistic
                </div>
              </th>
              {players.map((p) => (
                <th key={p.player_id} scope="col" className="min-w-44 py-3 pr-6 text-left font-normal">
                  <div className="flex items-start justify-between gap-2">
                    <PlayerHead player={p} />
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
                <th scope="colgroup" colSpan={columns} className="pt-10 pb-2 text-left font-heading text-section font-bold">
                  {group.title}
                  {group.note && <span className="block font-sans text-sm font-normal tracking-normal text-muted-foreground">{group.note}</span>}
                </th>
              </tr>
              {items.map((m) => <MetricRow key={m.metric_id} metric={m} view={view} />)}
            </tbody>
          ))}
        </table>
      </div>
      {fan && <Button variant="link" className="px-0" onClick={() => chooseMode('scout')}>Compare every statistic in scout mode</Button>}
    </div>
  )
}

/** Who is ahead on what: always the statistics by name, never a combined verdict. */
function Leads({ data, view, fan = false }: { data: ComparisonResponse; view: View; fan?: boolean }) {
  const led = data.metrics.map((m) => ({ label: m.label, by: leaderOf(m, view) })).filter((m) => m.by !== null)
  if (led.length === 0) return null
  return (
    <section aria-labelledby="leads-title" className={fan ? 'py-6' : undefined}>
      <h2 id="leads-title" className={fan ? 'text-display' : 'text-section'}>
        {fan ? `${orWords(data.players.map((p) => p.display_name))}?` : 'Who leads on what'}
      </h2>
      <p className="mt-1 text-sm text-muted-foreground">
        {view === 'per90' ? 'Per 90' : 'Season totals'}, over the {led.length} statistics with one clear leader.
      </p>
      <ul className="mt-5 grid grid-cols-[repeat(auto-fit,minmax(15rem,1fr))] gap-x-10 gap-y-6">
        {data.players.map((p) => {
          const own = led.filter((m) => m.by === p.player_id)
          return (
            <li key={p.player_id}>
              <h3 className="font-medium">
                {p.display_name} <span className="text-sm font-normal text-muted-foreground">{p.club.short_name}</span>
              </h3>
              <p className="mt-1 text-2xl font-semibold tabular-nums">
                Leads on {own.length} of {led.length}
              </p>
              {own.length > 0 && <p className="mt-2 text-sm text-ink-2">{own.map((m) => m.label).join(', ')}</p>}
            </li>
          )
        })}
      </ul>
    </section>
  )
}

const orWords = (names: string[]) => `${names.slice(0, -1).join(', ')} or ${names[names.length - 1]}`

const leaderOf = (m: ComparedMetric, view: View) => (view === 'total' ? m.leader_total : m.leader_per_90)

/** One statistic across the players: values side by side, the leader's marked, with bars sized to the row's largest value. */
function MetricRow({ metric, view }: { metric: ComparedMetric; view: View }) {
  // Per 90 is not meaningful for minutes, so that row always shows the season total.
  const useTotal = view === 'total' || NOT_PER_90.has(metric.metric_id)
  const values: StatValue[] = metric.values.map((v) => (useTotal ? v.total : v.per_90))
  const decimals = useTotal ? totalDecimals(metric.unit) : PER_90_DECIMALS
  const figures = values.map((v) => (v.state === 'recorded' ? v.value : null))
  // Bars only when every value is a recorded, non-negative figure and at least one is above zero.
  const max = figures.every((x): x is number => x !== null && x >= 0) ? Math.max(...(figures as number[])) : 0
  const leader = leaderOf(metric, view)
  const label = NOT_PER_90.has(metric.metric_id) && view === 'per90' ? `${metric.label} (season total)` : metric.label

  return (
    <tr className="border-b">
      <th scope="row" className="sticky left-0 bg-background py-2.5 pr-6 font-normal text-ink-2">
        {label}
        {metric.lower_leads && view === 'per90' && <span className="block text-sm text-muted-foreground">Lower leads</span>}
      </th>
      {values.map((v, i) => {
        const leads = metric.values[i].player_id === leader
        const percentile = useTotal ? null : metric.values[i].percentile.value
        return (
          <td key={metric.values[i].player_id} data-leads={leads || undefined} className="py-2.5 pr-6">
            <div className="flex items-center gap-3">
              <StatValueText stat={v} decimals={decimals} unit={useTotal ? metric.unit : undefined} className={cn('w-20 shrink-0 text-right', leads ? 'text-lg font-bold' : 'text-ink-2')} />
              {max > 0 && (
                <span aria-hidden className="h-3 w-full max-w-32">
                  <span className={cn('block h-full', leads ? 'bg-foreground' : 'bg-scale-3')} style={{ width: `${((figures[i] as number) / max) * 100}%` }} />
                </span>
              )}
              {percentile !== null && <PercentileChip percentile={percentile} />}
              {/* Always as wide, so chips and bars line up whether or not this player leads. */}
              <span className="w-10 shrink-0 text-sm text-ink-2">{leads && 'Leads'}</span>
            </div>
          </td>
        )
      })}
    </tr>
  )
}
