import type { Basis, DirectoryQuery, Order, Position } from '@/api/types'

export const PAGE_SIZE = 50
/** The API takes at most this many statistic columns and statistic minimums. */
export const MAX_COLUMNS = 4
export const MAX_MINIMUMS = 3
export const DEFAULT_COLUMNS = ['goals_scored', 'assists']
const POSITIONS: Position[] = ['GKP', 'DEF', 'MID', 'FWD']
const PLAIN_SORTS = ['name', 'age', 'minutes', 'price', 'selected_by']
const METRIC = /^[a-z0-9_]{1,64}$/

export interface StatMinimum {
  metric: string
  value: number
}

export interface DirectoryState {
  q: string
  positions: Position[]
  clubs: string[]
  includeInactive: boolean
  sort: string
  order: Order
  basis: Basis
  columns: string[]
  minMinutes: number | null
  ageMin: number | null
  ageMax: number | null
  priceMax: number | null
  minimums: StatMinimum[]
  /** 1-based. */
  page: number
}

/** Names run A to Z; everything else starts with the highest. */
export const defaultOrder = (sort: string): Order => (sort === 'name' ? 'asc' : 'desc')

function number(params: URLSearchParams, key: string, max: number): number | null {
  const text = params.get(key) ?? ''
  const n = Number(text)
  return /^\d+(\.\d+)?$/.test(text) && n <= max ? n : null
}

const whole = (n: number | null) => (n === null ? null : Math.floor(n))

/** The directory's state lives in the URL; anything malformed there is ignored. */
export function readParams(params: URLSearchParams): DirectoryState {
  const page = Number.parseInt(params.get('page') ?? '1', 10)
  const sort = METRIC.test(params.get('sort') ?? '') ? params.get('sort')! : 'name'
  const order = params.get('order')
  const asked = params.getAll('col')
  const columns = asked.length ? [...new Set(asked)].filter((c) => METRIC.test(c) && c !== 'none') : [...DEFAULT_COLUMNS]
  // A list sorted by a statistic always shows it.
  if (!PLAIN_SORTS.includes(sort) && !columns.includes(sort)) columns.unshift(sort)
  return {
    q: params.get('q') ?? '',
    positions: [...new Set(params.getAll('position'))].filter((p): p is Position => POSITIONS.includes(p as Position)),
    clubs: [...new Set(params.getAll('club'))].filter((c) => /^\d{1,9}$/.test(c)),
    includeInactive: params.get('inactive') === '1',
    sort,
    order: order === 'asc' || order === 'desc' ? order : defaultOrder(sort),
    basis: params.get('basis') === 'per90' ? 'per_90' : 'total',
    columns: columns.slice(0, MAX_COLUMNS),
    minMinutes: whole(number(params, 'minutes', 9999)),
    ageMin: whole(number(params, 'age_from', 99)),
    ageMax: whole(number(params, 'age_to', 99)),
    priceMax: number(params, 'price', 99),
    minimums: params.getAll('min').flatMap((m) => {
      const [, metric, value] = /^([a-z0-9_]{1,64}):(\d{1,6}(?:\.\d{1,4})?)$/.exec(m) ?? []
      return metric ? [{ metric, value: Number(value) }] : []
    }).slice(0, MAX_MINIMUMS),
    page: Number.isFinite(page) && page >= 1 ? page : 1,
  }
}

export function writeParams(state: DirectoryState): URLSearchParams {
  const params = new URLSearchParams()
  if (state.q.trim()) params.set('q', state.q.trim())
  POSITIONS.filter((p) => state.positions.includes(p)).forEach((p) => params.append('position', p))
  state.clubs.forEach((c) => params.append('club', c))
  if (state.includeInactive) params.set('inactive', '1')
  if (state.minMinutes !== null) params.set('minutes', String(state.minMinutes))
  if (state.ageMin !== null) params.set('age_from', String(state.ageMin))
  if (state.ageMax !== null) params.set('age_to', String(state.ageMax))
  if (state.priceMax !== null) params.set('price', String(state.priceMax))
  state.minimums.forEach((m) => params.append('min', `${m.metric}:${m.value}`))
  if (state.columns.length === 0) params.set('col', 'none')
  else if (state.columns.join() !== DEFAULT_COLUMNS.join()) state.columns.forEach((c) => params.append('col', c))
  if (state.basis === 'per_90') params.set('basis', 'per90')
  if (state.sort !== 'name') params.set('sort', state.sort)
  if (state.order !== defaultOrder(state.sort)) params.set('order', state.order)
  if (state.page > 1) params.set('page', String(state.page))
  return params
}

export function toQuery(state: DirectoryState): DirectoryQuery {
  return {
    q: state.q.trim() || undefined,
    position: state.positions,
    club: state.clubs,
    include_inactive: state.includeInactive,
    sort: state.sort === 'name' ? undefined : state.sort,
    order: state.order === defaultOrder(state.sort) ? undefined : state.order,
    basis: state.basis,
    column: state.columns,
    min_minutes: state.minMinutes ?? undefined,
    age_min: state.ageMin ?? undefined,
    age_max: state.ageMax ?? undefined,
    price_max: state.priceMax ?? undefined,
    stat_min: state.minimums.map((m) => `${m.metric}:${m.value}`),
    limit: PAGE_SIZE,
    offset: (state.page - 1) * PAGE_SIZE,
  }
}

export const hasFilters = (s: DirectoryState) =>
  Boolean(s.q.trim() || s.positions.length || s.clubs.length || s.includeInactive || s.minMinutes !== null
    || s.ageMin !== null || s.ageMax !== null || s.priceMax !== null || s.minimums.length)

/** The same view (sorting and columns) with no filters. */
export const withoutFilters = (s: DirectoryState): DirectoryState => ({
  ...s, q: '', positions: [], clubs: [], includeInactive: false, minMinutes: null, ageMin: null, ageMax: null,
  priceMax: null, minimums: [], page: 1,
})
