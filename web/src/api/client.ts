import type {
  ComparisonResponse, DirectoryQuery, DirectoryResponse, ForecastResponse, GameweeksResponse, LeadersQuery, LeadersResponse, LookupResponse, NextResponse, PercentilesResponse, Problem,
  Position, ProfileResponse, ReferenceResponse, SimilarOptions, SimilarResponse, TypesResponse,
} from './types'
import { account } from '@/state/account'

/** An API error with its problem details, or a network failure (status 0). */
export class ApiError extends Error {
  readonly status: number
  readonly problem: Problem | null

  constructor(status: number, problem: Problem | null, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.problem = problem
  }

  get code(): string {
    return this.problem?.code ?? (this.status === 0 ? 'network_error' : 'unknown_error')
  }
}

// Relative URLs: the Vite dev server proxies /api to the local API (vite.config.ts).
const BASE = '/api/v1'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(BASE + path, { headers: { Accept: 'application/json' }, ...init })
  } catch (error) {
    if (init?.signal?.aborted) throw error // a superseded request, dropped on purpose
    throw new ApiError(0, null, 'The data could not be reached.')
  }
  if (!response.ok) {
    let problem: Problem | null = null
    try {
      problem = (await response.json()) as Problem
    } catch {
      // not a problem-details body
    }
    throw new ApiError(response.status, problem, problem?.detail ?? `Request failed (${response.status})`)
  }
  return (await response.json()) as T
}

/** Scout data (map, trends, forecast): sent with the user's token where the site has accounts. */
async function locked<T>(path: string): Promise<T> {
  let token: string | null
  try {
    token = await account.token()
  } catch {
    throw new ApiError(0, null, 'Your sign-in could not be checked.')
  }
  return request<T>(path, token ? { headers: { Accept: 'application/json', Authorization: `Bearer ${token}` } } : undefined)
}

export function directoryParams(query: DirectoryQuery): URLSearchParams {
  const params = new URLSearchParams()
  if (query.q?.trim()) params.set('q', query.q.trim())
  query.position?.forEach((p) => params.append('position', p))
  query.club?.forEach((c) => params.append('club', c))
  if (query.include_inactive) params.set('include_inactive', 'true')
  if (query.sort) params.set('sort', query.sort)
  if (query.order) params.set('order', query.order)
  if (query.basis === 'per_90') params.set('basis', 'per_90')
  for (const key of ['min_minutes', 'age_min', 'age_max', 'price_max'] as const) {
    if (query[key] !== undefined) params.set(key, String(query[key]))
  }
  query.column?.forEach((c) => params.append('column', c))
  query.stat_min?.forEach((s) => params.append('stat_min', s))
  if (query.limit !== undefined) params.set('limit', String(query.limit))
  if (query.offset) params.set('offset', String(query.offset))
  return params
}

export function leadersParams(query: LeadersQuery): URLSearchParams {
  const params = new URLSearchParams({ metric: query.metric })
  if (query.basis === 'per_90') params.set('basis', 'per_90')
  if (query.order === 'asc') params.set('order', 'asc')
  query.position?.forEach((p) => params.append('position', p))
  for (const key of ['window', 'min_minutes', 'limit'] as const) {
    if (query[key] !== undefined) params.set(key, String(query[key]))
  }
  return params
}

/** The API accepts at most this many IDs per lookup (backend LOOKUP_MAX). */
export const LOOKUP_MAX = 100

export const api = {
  /** Players by ID; longer lists are split into several requests and merged in order. */
  lookup: async (ids: string[]): Promise<LookupResponse> => {
    const chunks: string[][] = []
    for (let i = 0; i < ids.length; i += LOOKUP_MAX) chunks.push(ids.slice(i, i + LOOKUP_MAX))
    const parts = await Promise.all(chunks.map((chunk) => {
      const params = new URLSearchParams(chunk.map((id) => ['player_id', id]))
      return request<LookupResponse>(`/lookup/players?${params}`)
    }))
    return { meta: parts[0].meta, found: parts.flatMap((p) => p.found), not_found: parts.flatMap((p) => p.not_found) }
  },
  reference: () => request<ReferenceResponse>('/reference'),
  players: (query: DirectoryQuery = {}, signal?: AbortSignal) => {
    const qs = directoryParams(query).toString()
    return request<DirectoryResponse>(`/players${qs ? `?${qs}` : ''}`, signal ? { signal } : undefined)
  },
  leaders: (query: LeadersQuery) => request<LeadersResponse>(`/leaders?${leadersParams(query)}`),
  player: (id: string) => request<ProfileResponse>(`/players/${encodeURIComponent(id)}`),
  similar: (id: string, limit?: number) =>
    request<SimilarResponse>(`/players/${encodeURIComponent(id)}/similar${limit ? `?limit=${limit}` : ''}`),
  /** The same method on a larger pool (players with fewer minutes): always low confidence. */
  similarExtended: (id: string, limit?: number) =>
    request<SimilarResponse>(`/players/${encodeURIComponent(id)}/similar/extended${limit ? `?limit=${limit}` : ''}`),
  next: (id: string, ageMax: number) => request<NextResponse>(`/players/${encodeURIComponent(id)}/next?age_max=${ageMax}`),
  similarOptions: () => request<SimilarOptions>('/similar/options'),
  percentiles: (id: string) => request<PercentilesResponse>(`/players/${encodeURIComponent(id)}/percentiles`),
  forecast: (id: string) => locked<ForecastResponse>(`/players/${encodeURIComponent(id)}/forecast`),
  gameweeks: (id: string) => locked<GameweeksResponse>(`/players/${encodeURIComponent(id)}/gameweeks`),
  types: (position: Position) => locked<TypesResponse>(`/types?position=${position}`),
  compare: (playerIds: string[], metricIds?: string[]) =>
    request<ComparisonResponse>('/comparison', {
      method: 'POST',
      headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
      body: JSON.stringify(metricIds ? { player_ids: playerIds, metric_ids: metricIds } : { player_ids: playerIds }),
    }),
}
