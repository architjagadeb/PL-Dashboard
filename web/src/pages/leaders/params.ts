import type { Basis, LeadersQuery, Order, Position } from '@/api/types'
import { NOT_PER_90 } from '@/lib/stat-groups'

export const FORM_WINDOW = 5
const POSITIONS: Position[] = ['GKP', 'DEF', 'MID', 'FWD']

export interface LeadersState {
  metric: string
  basis: Basis
  order: Order
  positions: Position[]
  /** The last five gameweeks instead of the season. */
  recent: boolean
  /** null: the API's own minimum for this basis and period. */
  minMinutes: number | null
}

/** The leaderboard's state lives in the URL: metric, basis, order, position (repeated), window, minutes. */
export function readLeaders(params: URLSearchParams): LeadersState {
  const metric = params.get('metric') ?? ''
  const id = /^[a-z0-9_]{1,64}$/.test(metric) ? metric : 'goals_scored'
  const minutes = params.get('minutes') ?? ''
  return {
    metric: id,
    basis: params.get('basis') === 'per90' && !NOT_PER_90.has(id) ? 'per_90' : 'total',
    order: params.get('order') === 'asc' ? 'asc' : 'desc',
    positions: POSITIONS.filter((p) => params.getAll('position').includes(p)),
    recent: params.get('window') === String(FORM_WINDOW),
    minMinutes: /^\d{1,4}$/.test(minutes) ? Number(minutes) : null,
  }
}

export function writeLeaders(state: LeadersState): URLSearchParams {
  const params = new URLSearchParams({ metric: state.metric })
  if (state.basis === 'per_90') params.set('basis', 'per90')
  if (state.order === 'asc') params.set('order', 'asc')
  state.positions.forEach((p) => params.append('position', p))
  if (state.recent) params.set('window', String(FORM_WINDOW))
  if (state.minMinutes !== null) params.set('minutes', String(state.minMinutes))
  return params
}

export const leadersQuery = (s: LeadersState, limit: number): LeadersQuery => ({
  metric: s.metric, basis: s.basis, order: s.order, position: s.positions,
  window: s.recent ? FORM_WINDOW : undefined, min_minutes: s.minMinutes ?? undefined, limit,
})

export const leadersHref = (over: Partial<LeadersState>) =>
  `/leaders?${writeLeaders({ metric: 'goals_scored', basis: 'total', order: 'desc', positions: [], recent: false, minMinutes: null, ...over })}`
