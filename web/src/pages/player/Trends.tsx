import { useState } from 'react'
import { useParams, useSearchParams } from 'react-router'
import { useGameweeks } from '@/api/hooks'
import type { GameweekItem, MetricOption, StatValue } from '@/api/types'
import { MetricSelect } from '@/components/scout/MetricSelect'
import { StatValueText } from '@/components/scout/StatValueText'
import { EmptyState, ErrorState, LoadingRows } from '@/components/scout/states'
import { formatNumber } from '@/lib/format'
import { PER_90_DECIMALS, totalDecimals } from '@/lib/stat-groups'
import { matchWords, rate, RECENT, statusWords } from '@/lib/trends'
import { cn } from '@/lib/utils'
import { useProfile } from '@/pages/player/context'

/** One statistic, gameweek by gameweek, over the minutes behind it. The statistic is in the URL. */
export function Trends() {
  const { id = '' } = useParams()
  const { player } = useProfile()
  const [params, setParams] = useSearchParams()
  const query = useGameweeks(id)
  if (query.isPending) return <LoadingRows rows={6} columns={3} label="Loading gameweeks" />
  if (query.isError) return <ErrorState error={query.error} onRetry={() => query.refetch()} />
  const { items, metrics } = query.data
  if (!items.some((i) => i.status === 'played')) {
    return <EmptyState figure="plot" title="No matches yet">{player.display_name} has not played this season.</EmptyState>
  }
  const options = metrics.filter((m) => m.metric_id !== 'minutes') // minutes are always drawn below
  const metric = options.find((m) => m.metric_id === params.get('stat'))
    ?? options.find((m) => m.metric_id === (player.position === 'GKP' ? 'saves' : player.position === 'DEF' ? 'tackles' : 'expected_goals'))
    ?? options[0]

  return (
    <div className="space-y-8">
      <MetricSelect
        label="Statistic"
        metrics={options}
        value={metric.metric_id}
        onChange={(stat) => {
          const next = new URLSearchParams(params)
          next.set('stat', stat)
          setParams(next, { replace: true, preventScrollReset: true })
        }}
        className="max-w-sm"
      />
      <dl className="flex flex-wrap gap-x-12 gap-y-4">
        <Rate label={`Last ${RECENT} gameweeks, per 90`} stat={rate(items.slice(-RECENT), metric.metric_id)} />
        <Rate label="Season, per 90" stat={rate(items, metric.metric_id)} />
      </dl>
      <Chart items={items} metric={metric} />
      <Matches items={items} metric={metric} />
    </div>
  )
}

function Rate({ label, stat }: { label: string; stat: StatValue }) {
  return (
    <div>
      <dt className="text-sm text-muted-foreground">{label}</dt>
      <dd className="mt-1 text-2xl font-medium"><StatValueText stat={stat} decimals={PER_90_DECIMALS} /></dd>
    </div>
  )
}

/**
 * Two rows of bars on the same gameweeks: the statistic, and the minutes that explain it. Each has
 * its own scale, so they are never drawn on one axis. The table below holds every figure, so the
 * drawing is hidden from screen readers; the line above it reads out the gameweek under the pointer.
 */
function Chart({ items, metric }: { items: GameweekItem[]; metric: MetricOption }) {
  const [at, setAt] = useState<number | null>(null)
  const values = items.map((i) => i.values[metric.metric_id] ?? null)
  const known = values.filter((v) => v !== null)
  const top = Math.max(0, ...known)
  const bottom = Math.min(0, ...known)
  const decimals = totalDecimals(metric.unit)
  const shown = at === null ? null : items[at]
  const longest = Math.max(90, ...items.map((i) => i.values.minutes ?? 0))
  const words = shown && (statusWords(shown)
    ?? `${values[at!] === null ? 'missing' : formatNumber(values[at!]!, decimals)}, ${shown.values.minutes ?? 'unknown'} minutes`)
  return (
    <figure aria-hidden className="rounded-xl border bg-card p-6 max-[60rem]:p-4">
      <p className="min-h-6 text-sm text-ink-2">
        {shown ? (
          <><span className="font-medium text-foreground">{words}</span> Gameweek {shown.gameweek}{shown.matches.length > 0 && `, ${matchWords(shown)}`}</>
        ) : `${metric.label} in each gameweek`}
      </p>
      <div className="mt-4 flex gap-3">
        <div className="flex h-48 w-9 shrink-0 flex-col justify-between text-right text-xs text-muted-foreground tabular-nums">
          <span>{formatNumber(top, decimals)}</span>
          <span>{formatNumber(bottom, bottom < 0 ? decimals : 0)}</span>
        </div>
        <div className="flex min-w-0 flex-1" onPointerLeave={(e) => { if (e.pointerType === 'mouse') setAt(null) }}>
          {items.map((item, i) => {
            const v = values[i]
            const span = top - bottom || 1
            return (
              <div
                key={item.gameweek}
                onPointerEnter={() => setAt(i)}
                onPointerDown={() => setAt(i)}
                className={cn('min-w-0 flex-1', at === i && 'bg-muted')}
              >
                <div className="relative h-48">
                  <span className="absolute inset-x-0 h-px bg-border" style={{ bottom: `${(-bottom / span) * 100}%` }} />
                  {v !== null && v !== 0 && (
                    <span
                      className={cn('absolute inset-x-px mx-auto max-w-6', at === i ? 'bg-foreground' : 'bg-bar', v > 0 ? 'rounded-t-sm' : 'rounded-b-sm')}
                      style={{ bottom: `${((Math.min(0, v) - bottom) / span) * 100}%`, height: `${(Math.abs(v) / span) * 100}%` }}
                    />
                  )}
                </div>
                <div className="relative mt-3 h-10 border-b">
                  {item.values.minutes != null && (
                    <span className="absolute inset-x-px bottom-0 mx-auto max-w-6 bg-scale-2" style={{ height: `${(item.values.minutes / longest) * 100}%` }} />
                  )}
                </div>
                <p className={cn('mt-1 text-center text-xs text-muted-foreground tabular-nums', i % 5 !== 4 && i !== 0 && 'max-[60rem]:invisible')}>
                  {item.gameweek}
                </p>
              </div>
            )
          })}
        </div>
      </div>
      <figcaption className="mt-3 text-sm text-muted-foreground">
        Tall bars: {metric.label}. Short bars: minutes played. Numbers: gameweeks.
      </figcaption>
    </figure>
  )
}

function Matches({ items, metric }: { items: GameweekItem[]; metric: MetricOption }) {
  return (
    <section aria-labelledby="matches-title">
      <h2 id="matches-title" className="text-section font-semibold">Match by match</h2>
      <table className="mt-3 w-full max-w-3xl text-left">
        <thead>
          <tr className="border-b text-sm text-muted-foreground">
            <th scope="col" className="py-2 pr-4 font-normal"><span className="max-[30rem]:hidden">Gameweek</span><span aria-hidden className="min-[30rem]:hidden">GW</span></th>
            <th scope="col" className="py-2 pr-4 font-normal">Opponent</th>
            <th scope="col" className="py-2 pr-4 text-right font-normal">Minutes</th>
            <th scope="col" className="py-2 text-right font-normal">{metric.label}</th>
          </tr>
        </thead>
        <tbody>
          {[...items].reverse().map((item) => {
            const status = statusWords(item)
            const value = item.values[metric.metric_id] ?? null
            const minutes = item.values.minutes ?? null
            return (
              <tr key={item.gameweek} className="border-b">
                <th scope="row" className="py-2.5 pr-4 font-normal tabular-nums">{item.gameweek}</th>
                <td className="py-2.5 pr-4 text-ink-2"><span className="max-[30rem]:text-sm">{matchWords(item) || 'None'}</span></td>
                {status ? (
                  <td colSpan={2} className="py-2.5 text-right text-muted-foreground">{status}</td>
                ) : (
                  <>
                    <td className="py-2.5 pr-4 text-right"><StatValueText stat={{ value: minutes, state: minutes === null ? 'missing' : 'recorded' }} /></td>
                    <td className="py-2.5 text-right font-medium">
                      <StatValueText stat={{ value, state: value === null ? 'missing' : 'recorded' }} decimals={totalDecimals(metric.unit)} />
                    </td>
                  </>
                )}
              </tr>
            )
          })}
        </tbody>
      </table>
    </section>
  )
}
