import type { ReactNode } from 'react'
import { useParams } from 'react-router'
import { CalendarRange } from 'lucide-react'
import { useForecast } from '@/api/hooks'
import type { ForecastRange, ForecastResponse } from '@/api/types'
import { Notice, NoticeList } from '@/components/scout/Notice'
import { EmptyState, ErrorState, LoadingRows } from '@/components/scout/states'
import { formatChance, formatDate, formatNumber } from '@/lib/format'
import { PER_90_DECIMALS } from '@/lib/stat-groups'

const MATCH_MINUTES = 90

/** The next gameweeks: chance of playing, total minutes, and xG and xA per 90, each with its range. */
export function Forecast() {
  const { id = '' } = useParams()
  const query = useForecast(id)
  if (query.isPending) return <LoadingRows rows={4} columns={3} label="Loading forecast" />
  if (query.isError) return <ErrorState error={query.error} onRetry={() => query.refetch()} />
  const data = query.data
  if (data.status !== 'ok') {
    return (
      <EmptyState
        icon={CalendarRange}
        title={data.status === 'unavailable' ? 'Forecasts are not available yet' : 'No forecast for this player'}
      >
        {data.reason}
      </EmptyState>
    )
  }
  return <ForecastCards data={data} />
}

function ForecastCards({ data }: { data: ForecastResponse }) {
  const first = data.gameweeks[0]
  const last = data.gameweeks[data.gameweeks.length - 1]
  // One scale for the per-90 forecasts, so their drawings can be read against each other.
  const per90Max = Math.max(0.1, ...data.per_90.map((f) => f.high ?? f.value))
  const minutesMax = Math.max(MATCH_MINUTES * data.gameweeks.length, data.minutes?.high ?? 0)
  return (
    <div className="space-y-6">
      <p className="max-w-prose">
        Gameweeks {first} to {last}, forecast from data to gameweek {data.origin_gameweek}
        {data.model && ` (made ${formatDate(data.model.created_utc)})`}.
      </p>
      <section aria-label="Notes on this forecast" className="rounded-lg border bg-card px-4">
        <NoticeList notices={data.notices} label="Forecast notices" className="border-b-0 [&>p:first-child]:border-t-0" />
        <Notice className={data.notices.length ? undefined : 'border-t-0'}>
          It is made from past matches and the fixture list. Injury news and suspensions are not included.
        </Notice>
      </section>
      <div className="grid grid-cols-2 items-start gap-4 max-[60rem]:grid-cols-1">
        {data.plays.length > 0 && (
          <Card id="plays" title="Chance of playing" note={`At least one minute in the gameweek.${data.plays.some((p) => p.probability === 0) ? ' 0% means the club has no match.' : ''}`}>
            <dl className="mt-5 grid grid-cols-3 gap-3">
              {data.plays.map((p) => (
                <div key={p.gameweek} className="flex min-w-0 flex-col gap-2 rounded-lg bg-muted px-4 py-4 max-[30rem]:px-3">
                  <dt className="text-sm text-muted-foreground">Gameweek {p.gameweek}</dt>
                  <dd className="text-2xl leading-tight font-medium tabular-nums">{formatChance(p.probability)}</dd>
                </div>
              ))}
            </dl>
          </Card>
        )}
        {data.minutes && (
          <Card id="minutes" title="Minutes" note={`Total over the ${data.gameweeks.length} gameweeks.`}>
            <RangeFigure range={data.minutes} max={minutesMax} decimals={0} unit="min" coverage={data.coverage} />
          </Card>
        )}
        {data.per_90.map((f) => (
          <Card key={f.metric_id} id={f.metric_id} title={f.label} note="Per 90 minutes played.">
            <RangeFigure range={f} max={per90Max} decimals={PER_90_DECIMALS} unit="per 90" coverage={data.coverage} />
          </Card>
        ))}
      </div>
    </div>
  )
}

function Card({ id, title, note, children }: { id: string; title: string; note: string; children: ReactNode }) {
  return (
    <section aria-labelledby={`forecast-${id}`} className="rounded-xl border bg-card p-6 max-[60rem]:p-5">
      <h2 id={`forecast-${id}`} className="text-section font-semibold">{title}</h2>
      <p className="mt-1 text-sm text-muted-foreground">{note}</p>
      {children}
    </section>
  )
}

/** The forecast and its range in words, with the same drawn on a scale from zero (decoration). */
function RangeFigure({ range, max, decimals, unit, coverage }: {
  range: ForecastRange
  max: number
  decimals: number
  unit: string
  coverage: number | null
}) {
  const { value, low, high } = range
  const at = (x: number) => `${Math.min(100, Math.max(0, (x / max) * 100))}%`
  const hasRange = low !== null && high !== null
  return (
    <>
      <p className="mt-4 text-2xl leading-tight font-medium tabular-nums">
        {formatNumber(value, decimals)}
        <span className="text-sm font-normal text-muted-foreground"> {unit}</span>
      </p>
      <p className="mt-1 text-sm text-ink-2 tabular-nums">
        {hasRange
          ? `${coverage ? `${Math.round(coverage * 100)}% range` : 'Range'}: ${formatNumber(low, decimals)} to ${formatNumber(high, decimals)}`
          : 'No range: it could not be calibrated.'}
      </p>
      <div aria-hidden className="mt-4">
        <div className="relative h-4">
          <span className="absolute inset-x-0 top-1/2 h-px bg-input" />
          {hasRange && (
            <span className="absolute top-1/2 h-2 -translate-y-1/2 bg-bar" style={{ left: at(low), right: `calc(100% - ${at(high)})` }} />
          )}
          <span className="absolute inset-y-0 w-0.5 -translate-x-1/2 bg-foreground" style={{ left: at(value) }} />
        </div>
        <div className="mt-1 flex justify-between text-xs text-muted-foreground tabular-nums">
          <span>0</span>
          <span>{formatNumber(max, decimals)}</span>
        </div>
      </div>
    </>
  )
}
