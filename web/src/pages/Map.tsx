import { Link, useSearchParams } from 'react-router'
import { usePlayers, useReference, useTypes } from '@/api/hooks'
import type { MetricOption, PlayerType, Position, TypesResponse } from '@/api/types'
import { MetricSelect } from '@/components/scout/MetricSelect'
import { NoticeList } from '@/components/scout/Notice'
import { Segments } from '@/components/scout/Segments'
import { EmptyState, ErrorState, LoadingRows } from '@/components/scout/states'
import { formatNumber } from '@/lib/format'
import { POSITION_PLURAL } from '@/lib/labels'
import { PER_90_DECIMALS } from '@/lib/stat-groups'
import { listWords } from '@/lib/summary'
import { useDocumentTitle } from '@/lib/title'
import { defaultAxes, type MapState, MINUTES, readMap, writeMap } from '@/pages/map/params'
import { Mark, type Point, Scatter } from '@/pages/map/Scatter'
import { useShortlist } from '@/state/shortlist'

const POSITIONS: Position[] = ['GKP', 'DEF', 'MID', 'FWD']
const LIMIT = 200
/** Differences from the group smaller than this many standard deviations are not worth naming. */
const NOTABLE = 0.4

/** One position on two per-90 statistics, with the player types where the data supports any. */
export function PlayerMap() {
  useDocumentTitle('Player map')
  const [params, setParams] = useSearchParams()
  const state = readMap(params)
  const update = (over: Partial<MapState>) => setParams(writeMap({ ...state, ...over }), { replace: true, preventScrollReset: true })
  const reference = useReference()
  const metrics = (reference.data?.metrics ?? []).filter((m) => m.per_90)
  const find = (id: string): MetricOption => metrics.find((m) => m.metric_id === id) ?? { metric_id: id, label: id, unit: 'count', per_90: true }
  const x = find(state.x)
  const y = find(state.y)
  const players = usePlayers({
    position: [state.position], min_minutes: state.minMinutes, basis: 'per_90', limit: LIMIT,
    column: [...new Set([state.x, state.y])], sort: state.y,
  })
  const types = useTypes(state.position).data
  const saved = new Set(useShortlist().map((e) => e.player_id))
  const names = (types?.types ?? []).map((t) => `type ${t.id}`)
  const group = POSITION_PLURAL[state.position]

  // While another position loads, the previous rows are still here: never draw them with its types.
  const items = (players.data?.items ?? []).filter((p) => p.position === state.position)
  const points: Point[] = items.flatMap((p) => {
    const value = (id: string) => p.stats.find((s) => s.metric_id === id)?.per_90.value ?? null
    const [vx, vy] = [value(state.x), value(state.y)]
    if (vx === null || vy === null) return []
    const shares = types?.members[p.player_id]
    const type = shares ? shares.indexOf(Math.max(...shares)) : null
    return [{ id: p.player_id, name: p.display_name, club: p.club.short_name, x: vx, y: vy, minutes: p.minutes.value,
      type, share: type === null ? null : shares![type], saved: saved.has(p.player_id) }]
  })

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-title font-semibold">Player map</h1>
        <p className="text-ink-2">Any two statistics per 90, one position at a time. Your shortlist is outlined.</p>
      </header>
      <div className="flex flex-wrap items-center gap-3">
        <Segments
          label="Position"
          value={state.position}
          onChange={(position) => update({ position, ...defaultAxes(position) })}
          options={POSITIONS.map((p) => ({ value: p, label: p }))}
        />
        <Segments
          label="Minutes"
          value={String(state.minMinutes)}
          onChange={(m) => update({ minMinutes: Number(m) })}
          options={MINUTES.map((m) => ({ value: String(m), label: `${m}+ min` }))}
        />
        <MetricSelect label="Across" metrics={metrics} value={state.x} onChange={(id) => update({ x: id })} className="max-w-72" />
        <MetricSelect label="Up" metrics={metrics} value={state.y} onChange={(id) => update({ y: id })} className="max-w-72" />
      </div>
      {players.isError ? (
        <ErrorState error={players.error} onRetry={() => players.refetch()} />
      ) : players.isPending || (players.isPlaceholderData && points.length === 0) ? (
        <LoadingRows rows={8} columns={3} label="Loading the map" />
      ) : points.length === 0 ? (
        <EmptyState figure="plot" title="Nobody to plot">No {group} with {state.minMinutes}+ minutes have both statistics.</EmptyState>
      ) : (
        <>
          <Scatter points={points} x={x} y={y} typeNames={names} />
          {types && <Types data={types} group={group} />}
          <details className="rounded-xl border bg-card px-6 py-4 max-[60rem]:px-4">
            <summary className="cursor-pointer py-1 font-medium">All {points.length} players as a table</summary>
            <PointTable points={points} x={x} y={y} names={names} />
          </details>
        </>
      )}
    </div>
  )
}

function Types({ data, group }: { data: TypesResponse; group: string }) {
  if (data.status !== 'ok') {
    return (
      <section aria-labelledby="types-title">
        <h2 id="types-title" className="text-section font-semibold">No player types for {group}</h2>
        <p className="mt-1 max-w-prose text-ink-2">{data.reason}</p>
      </section>
    )
  }
  return (
    <section aria-labelledby="types-title" className="space-y-4">
      <div>
        <h2 id="types-title" className="text-section font-semibold">Player types</h2>
        <p className="mt-1 max-w-prose text-ink-2">
          Among {data.pool_size} {group} with {data.min_minutes}+ minutes, the numbers fall into {data.types.length} groups.
        </p>
      </div>
      <ul className="grid grid-cols-[repeat(auto-fit,minmax(18rem,1fr))] gap-4">
        {data.types.map((t, i) => (
          <li key={t.id} className="rounded-lg border bg-card p-5">
            <h3 className="flex items-center gap-3 font-medium"><Mark type={i} />Type {t.id}, {t.players} players</h3>
            <p className="mt-2 text-ink-2">{typeWords(t)}</p>
          </li>
        ))}
      </ul>
      {data.checks && (
        <p className="max-w-prose text-sm text-muted-foreground">
          How firm this is, from 0 (chance) to 1 (always the same): {formatNumber(data.checks.refit, 2)} when a fifth of the players are left
          out, and {formatNumber(data.checks.halves, 2)} between odd and even gameweeks. So some players would change type with other matches.
        </p>
      )}
      <NoticeList notices={data.notices} label="About player types" />
    </section>
  )
}

function typeWords(type: PlayerType): string {
  const by = [...type.statistics].sort((a, b) => Math.abs(b.difference) - Math.abs(a.difference)).filter((s) => Math.abs(s.difference) >= NOTABLE)
  const words = (more: boolean) => listWords(by.filter((s) => s.difference > 0 === more).map((s) => s.label.toLowerCase()))
  const parts = [words(true) && `More ${words(true)}.`, words(false) && `Fewer ${words(false)}.`].filter(Boolean)
  return parts.join(' ') || 'Close to the average on every statistic.'
}

function PointTable({ points, x, y, names }: { points: Point[]; x: MetricOption; y: MetricOption; names: string[] }) {
  return (
    <div className="mt-3 overflow-x-auto">
      <table className="w-full min-w-[36rem] text-left">
        <caption className="sr-only">Every player on the map, highest {y.label} first</caption>
        <thead>
          <tr className="border-b text-sm text-muted-foreground">
            <th scope="col" className="py-2 pr-4 font-normal">Player</th>
            {names.length > 0 && <th scope="col" className="py-2 pr-4 font-normal">Type</th>}
            <th scope="col" className="py-2 pr-4 text-right font-normal">Minutes</th>
            <th scope="col" className="py-2 pr-4 text-right font-normal">{x.label}</th>
            <th scope="col" className="py-2 text-right font-normal">{y.label}</th>
          </tr>
        </thead>
        <tbody>
          {[...points].sort((a, b) => b.y - a.y).map((p) => (
            <tr key={p.id} className="border-b">
              <th scope="row" className="py-2 pr-4 font-normal">
                <Link to={`/players/${encodeURIComponent(p.id)}`} className="font-medium underline-offset-4 hover:underline">{p.name}</Link>{' '}
                <span className="text-sm text-muted-foreground">{p.club}</span>
              </th>
              {names.length > 0 && (
                <td className="py-2 pr-4 text-sm text-ink-2">
                  {p.type === null ? 'None' : `${names[p.type].replace('type ', '')}, ${Math.round((p.share ?? 0) * 100)}%`}
                </td>
              )}
              <td className="py-2 pr-4 text-right tabular-nums">{p.minutes === null ? '' : formatNumber(p.minutes)}</td>
              <td className="py-2 pr-4 text-right tabular-nums">{formatNumber(p.x, PER_90_DECIMALS)}</td>
              <td className="py-2 text-right tabular-nums">{formatNumber(p.y, PER_90_DECIMALS)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
