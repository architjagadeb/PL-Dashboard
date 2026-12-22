import type { Basis, MetricOption, StatValue } from '@/api/types'
import { PER_90_DECIMALS, totalDecimals } from '@/lib/stat-groups'

const DATE = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' })

/** "17 Dec 2026" from an ISO time; the date the dataset was committed, in UTC. */
export function formatDate(iso: string): string {
  const date = new Date(iso)
  return Number.isNaN(date.getTime()) ? iso : DATE.format(date)
}

const formats = new Map<number, Intl.NumberFormat>()

/** A figure with a fixed number of decimals (integers keep none unless asked), grouped in thousands. */
export function formatNumber(value: number, decimals?: number): string {
  const places = decimals ?? (Number.isInteger(value) ? 0 : 2)
  let format = formats.get(places)
  if (!format) {
    format = new Intl.NumberFormat('en-GB', { minimumFractionDigits: places, maximumFractionDigits: places })
    formats.set(places, format)
  }
  return format.format(value)
}

/**
 * A probability as a whole percent, never a flat 0% or 100% for something uncertain. An exact 0 is
 * certain: the club has no fixture that gameweek.
 */
export function formatChance(probability: number): string {
  if (probability === 0) return '0%'
  if (probability < 0.01) return 'Under 1%'
  if (probability > 0.99) return 'Over 99%'
  return `${Math.round(probability * 100)}%`
}

/** Unit suffixes worth showing. "count" and the FPL indices need none: the statistic's label names them. */
const UNIT_SUFFIX: Record<string, string> = { minutes: 'min', 'FPL points': 'pts' }

export function unitSuffix(unit: string | undefined): string | null {
  return unit ? (UNIT_SUFFIX[unit] ?? null) : null
}

/** Why a value has no figure, in words (API_DESIGN A-2). */
export const STATE_REASON: Record<Exclude<StatValue['state'], 'recorded'>, string> = {
  missing: 'Missing from the data',
  not_recorded: 'Not recorded by the data provider this season',
  undefined: 'Not defined: no minutes played',
}

/** "£10.5m" from millions of pounds. */
export const formatPrice = (millions: number) => `£${millions.toFixed(1)}m`

export const GOALS_MINUS_XG = 'goals_minus_expected'

/** A value with the decimals its statistic and basis call for; goals minus xG always shows its sign. */
export function formatRanked(stat: StatValue, metric: Pick<MetricOption, 'metric_id' | 'unit'>, basis: Basis): string {
  if (stat.value === null) return ''
  const text = formatNumber(stat.value, basis === 'per_90' ? PER_90_DECIMALS : totalDecimals(metric.unit))
  return metric.metric_id === GOALS_MINUS_XG && stat.value > 0 ? `+${text}` : text
}
