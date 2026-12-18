import type { DirectoryQuery, Position } from '@/api/types'

export const PAGE_SIZE = 50
const POSITIONS: Position[] = ['GKP', 'DEF', 'MID', 'FWD']

export interface DirectoryState {
  q: string
  positions: Position[]
  clubs: string[]
  includeInactive: boolean
  /** 1-based. */
  page: number
}

/** The directory's state lives in the URL: q, position (repeated), club (repeated), inactive, page. */
export function readParams(params: URLSearchParams): DirectoryState {
  const page = Number.parseInt(params.get('page') ?? '1', 10)
  return {
    q: params.get('q') ?? '',
    positions: [...new Set(params.getAll('position'))].filter((p): p is Position => POSITIONS.includes(p as Position)),
    clubs: [...new Set(params.getAll('club'))].filter((c) => /^\d{1,9}$/.test(c)),
    includeInactive: params.get('inactive') === '1',
    page: Number.isFinite(page) && page >= 1 ? page : 1,
  }
}

export function writeParams(state: DirectoryState): URLSearchParams {
  const params = new URLSearchParams()
  if (state.q.trim()) params.set('q', state.q.trim())
  POSITIONS.filter((p) => state.positions.includes(p)).forEach((p) => params.append('position', p))
  state.clubs.forEach((c) => params.append('club', c))
  if (state.includeInactive) params.set('inactive', '1')
  if (state.page > 1) params.set('page', String(state.page))
  return params
}

export function toQuery(state: DirectoryState): DirectoryQuery {
  return {
    q: state.q.trim() || undefined,
    position: state.positions,
    club: state.clubs,
    include_inactive: state.includeInactive,
    limit: PAGE_SIZE,
    offset: (state.page - 1) * PAGE_SIZE,
  }
}

export const hasFilters = (s: DirectoryState) =>
  Boolean(s.q.trim() || s.positions.length || s.clubs.length || s.includeInactive)
