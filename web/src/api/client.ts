import type {
  ComparisonResponse, DirectoryQuery, DirectoryResponse, Problem, ProfileResponse, ReferenceResponse,
  SimilarResponse,
} from './types'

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
  } catch {
    throw new ApiError(0, null, 'The local API could not be reached. Is it running?')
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

export function directoryParams(query: DirectoryQuery): URLSearchParams {
  const params = new URLSearchParams()
  if (query.q?.trim()) params.set('q', query.q.trim())
  query.position?.forEach((p) => params.append('position', p))
  query.club?.forEach((c) => params.append('club', c))
  if (query.include_inactive) params.set('include_inactive', 'true')
  if (query.limit !== undefined) params.set('limit', String(query.limit))
  if (query.offset) params.set('offset', String(query.offset))
  return params
}

export const api = {
  reference: () => request<ReferenceResponse>('/reference'),
  players: (query: DirectoryQuery = {}) => {
    const qs = directoryParams(query).toString()
    return request<DirectoryResponse>(`/players${qs ? `?${qs}` : ''}`)
  },
  player: (id: string) => request<ProfileResponse>(`/players/${encodeURIComponent(id)}`),
  similar: (id: string, limit?: number) =>
    request<SimilarResponse>(`/players/${encodeURIComponent(id)}/similar${limit ? `?limit=${limit}` : ''}`),
  compare: (playerIds: string[], metricIds?: string[]) =>
    request<ComparisonResponse>('/comparison', {
      method: 'POST',
      headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
      body: JSON.stringify(metricIds ? { player_ids: playerIds, metric_ids: metricIds } : { player_ids: playerIds }),
    }),
}
