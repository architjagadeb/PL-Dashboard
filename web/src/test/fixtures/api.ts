import type { Basis, ComparisonResponse, DirectoryItem, DirectoryResponse, ForecastResponse, GameweeksResponse, LeadersResponse, Market, MetricOption, PercentilesResponse, PlayerSummary, ProfileResponse, ReferenceResponse, SeasonStat, SimilarOptions, SimilarResponse, TypesResponse } from '@/api/types'
import { makePlayer } from '@/test/fixtures/players'

// A fake local API over synthetic players, filtering like backend/api/directory.py. Test-only.
export const META = { dataset_version: '1', data_as_of: '2026-08-29T06:00:12Z', latest_final_gameweek: 2, metric_definitions_version: 'x' }

export const CLUBS = [
  { club_id: '1', name: 'Alpha Town', short_name: 'ALP' },
  { club_id: '2', name: 'Beta United', short_name: 'BET' },
]

export const REFERENCE: ReferenceResponse = {
  meta: META,
  clubs: CLUBS,
  positions: [{ code: 'GKP', label: 'Goalkeeper' }, { code: 'DEF', label: 'Defender' }, { code: 'MID', label: 'Midfielder' }, { code: 'FWD', label: 'Forward' }],
  metrics: [
    { metric_id: 'minutes', label: 'Minutes played', unit: 'minutes', per_90: false },
    { metric_id: 'goals_scored', label: 'Goals scored', unit: 'count', per_90: true },
    { metric_id: 'assists', label: 'Assists', unit: 'count', per_90: true },
    { metric_id: 'tackles', label: 'Tackles', unit: 'count', per_90: true },
    { metric_id: 'expected_goals', label: 'Expected Goals', unit: 'xG', per_90: true },
    { metric_id: 'expected_assists', label: 'Expected Assists', unit: 'xG', per_90: true },
    { metric_id: 'goals_minus_expected', label: 'Goals minus xG', unit: 'xG', per_90: true },
  ],
}

export const SIMILAR_OPTIONS: SimilarOptions = {
  meta: META, default_min_minutes: 900, opt_in_min_minutes: 450, floor_min_minutes: 450, final_gameweeks: 2, available: true,
  description: 'Adds players with 450+ minutes. These lists are shown as low confidence.',
}

export const NO_TYPES: TypesResponse = {
  meta: META, position: 'MID', status: 'not_offered', reason: 'Only 4 players have enough minutes; at least 40 are needed.', model: null,
  min_minutes: 450, pool_size: 4, checks: null, types: [], members: {}, notices: [],
}

export function makeSquad(n: number): PlayerSummary[] {
  const positions = ['GKP', 'DEF', 'MID', 'FWD'] as const
  return Array.from({ length: n }, (_, i) => makePlayer({
    player_id: String(i + 1),
    display_name: `Player ${String(i + 1).padStart(3, '0')}`,
    club: CLUBS[i % 2],
    position: positions[i % 4],
    minutes: i === 2 ? { value: null, state: 'missing' } : { value: 90 * i, state: 'recorded' },
    lifecycle_status: i % 10 === 9 ? 'inactive' : 'active',
  }))
}

export const MARKET: Market = { price: { value: 5.5, state: 'recorded' }, selected_by: { value: 12.3, state: 'recorded' } }

/** A directory row: every statistic is the player's number, and half of it per 90. */
export function makeItem(player: PlayerSummary, columns: string[] = []): DirectoryItem {
  const n = Number(player.player_id)
  return { ...player, market: MARKET, stats: columns.map((metric_id) => ({ metric_id, total: { value: n, state: 'recorded' }, per_90: { value: n / 2, state: 'recorded' } })) }
}

/** The active players in reverse order of ID, whose number is the value. */
function makeLeaders(players: PlayerSummary[], url: URL): LeadersResponse {
  const q = url.searchParams
  const id = q.get('metric')!
  const metric: MetricOption = REFERENCE.metrics.find((m) => m.metric_id === id) ?? { metric_id: id, label: id, unit: 'count', per_90: true }
  const basis = (q.get('basis') ?? 'total') as Basis
  const window = q.get('window')
  const pos = q.getAll('position')
  const order = q.get('order') === 'asc' ? 'asc' : 'desc'
  const hits = players.filter((p) => p.lifecycle_status === 'active' && (!pos.length || pos.includes(p.position))).reverse()
  return {
    meta: META, metric, basis, order,
    period: { kind: window ? 'gameweek_range' : 'current_season', season: '2026/27', from_gameweek: 1, to_gameweek: 2 },
    min_minutes: Number(q.get('min_minutes') ?? (basis === 'per_90' ? 900 : 0)), ranked: hits.length,
    items: hits.slice(0, Number(q.get('limit') ?? 10)).map((player, i) => ({
      place: i + 1, player, value: { value: order === 'asc' ? -Number(player.player_id) : Number(player.player_id), state: 'recorded' }, minutes: 90,
    })),
  }
}

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })

export function fakeApi(
  players: PlayerSummary[],
  profiles: Record<string, ProfileResponse> = {},
  similar: Record<string, (limit: number | null) => SimilarResponse> = {},
  insights: { options?: SimilarOptions; extended?: Record<string, (limit: number | null) => SimilarResponse>; percentiles?: Record<string, PercentilesResponse>; forecast?: Record<string, ForecastResponse>; gameweeks?: Record<string, GameweeksResponse>; types?: TypesResponse } = {},
) {
  const calls: URL[] = []
  const bodies: unknown[] = []
  const fetch = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
    const url = new URL(String(input), 'http://localhost')
    calls.push(url)
    if (url.pathname === '/api/v1/comparison') {
      const body = JSON.parse(String(init?.body)) as { player_ids: string[] }
      bodies.push(body)
      const ids = [...new Set(body.player_ids)]
      const unknown = ids.filter((id) => !profiles[id])
      if (unknown.length) {
        return json({ type: 'about:blank', title: 'Player not found', status: 404, detail: 'Some players were not found.',
          code: 'player_not_found', unknown_ids: unknown }, 404)
      }
      return json(makeComparison(ids.map((id) => profiles[id])))
    }
    if (url.pathname === '/api/v1/reference') return json(REFERENCE)
    if (url.pathname === '/api/v1/types') return json(insights.types ?? NO_TYPES)
    if (url.pathname === '/api/v1/leaders') return json(makeLeaders(players, url))
    if (url.pathname === '/api/v1/lookup/players') {
      const ids = [...new Set(url.searchParams.getAll('player_id'))]
      const byId = new Map(players.map((p) => [p.player_id, p]))
      return json({ meta: META, found: ids.filter((id) => byId.has(id)).map((id) => byId.get(id)), not_found: ids.filter((id) => !byId.has(id)) })
    }
    const sim = url.pathname.match(/^\/api\/v1\/players\/([^/]+)\/similar$/)
    if (sim) {
      const make = similar[decodeURIComponent(sim[1])]
      const limit = url.searchParams.get('limit')
      if (make) return json(make(limit ? Number(limit) : null))
    }
    if (url.pathname === '/api/v1/similar/options') return json(insights.options ?? SIMILAR_OPTIONS)
    const ext = url.pathname.match(/^\/api\/v1\/players\/([^/]+)\/similar\/extended$/)
    if (ext) {
      const make = insights.extended?.[decodeURIComponent(ext[1])]
      const limit = url.searchParams.get('limit')
      if (make) return json(make(limit ? Number(limit) : null))
    }
    const insight = url.pathname.match(/^\/api\/v1\/players\/([^/]+)\/(percentiles|forecast|gameweeks)$/)
    if (insight) {
      const body = insights[insight[2] as 'percentiles' | 'forecast' | 'gameweeks']?.[decodeURIComponent(insight[1])]
      if (body) return json(body)
    }
    const profile = url.pathname.match(/^\/api\/v1\/players\/([^/]+)$/)
    if (profile) {
      const found = profiles[decodeURIComponent(profile[1])]
      return found ? json(found) : json({
        type: 'about:blank', title: 'Player not found', status: 404,
        detail: `No player with ID ${decodeURIComponent(profile[1])}.`, code: 'player_not_found',
      }, 404)
    }
    if (url.pathname === '/api/v1/players') {
      const q = url.searchParams.get('q')?.toLowerCase() ?? ''
      const pos = url.searchParams.getAll('position')
      const clubs = url.searchParams.getAll('club')
      const inactive = url.searchParams.get('include_inactive') === 'true'
      const limit = Number(url.searchParams.get('limit') ?? 50)
      const offset = Number(url.searchParams.get('offset') ?? 0)
      const hits = players.filter((p) =>
        (!q || p.display_name.toLowerCase().includes(q))
        && (inactive || q || p.lifecycle_status === 'active')
        && (!pos.length || pos.includes(p.position))
        && (!clubs.length || clubs.includes(p.club.club_id)))
      const items = hits.slice(offset, offset + limit)
      const body: DirectoryResponse = {
        meta: META, total: hits.length, excluded_missing_count: 0,
        items: items.map((p) => makeItem(p, url.searchParams.getAll('column'))),
        empty_reason: items.length ? null : hits.length
          ? { code: 'offset_beyond_results', message: `There are ${hits.length} matching players; the offset is past the end.` }
          : { code: 'no_players_match', message: 'No players match the search and filters.' },
      }
      return json(body)
    }
    return json({ type: 'about:blank', title: 'Not found', status: 404, detail: 'Not found', code: 'not_found' }, 404)
  })
  return { fetch, calls, bodies, playerCalls: () => calls.filter((u) => u.pathname === '/api/v1/players') }
}

// The 26 catalogue codes, labels and units (statistic table), with synthetic values.
const CATALOGUE: [string, string, string][] = [
  ['minutes', 'Minutes played', 'minutes'], ['goals_scored', 'Goals scored', 'count'], ['assists', 'Assists', 'count'],
  ['clean_sheets', 'Clean sheets', 'count'], ['goals_conceded', 'Goals conceded', 'count'], ['own_goals', 'Own goals', 'count'],
  ['penalties_saved', 'Penalties saved', 'count'], ['penalties_missed', 'Penalties missed', 'count'],
  ['yellow_cards', 'Yellow cards', 'count'], ['red_cards', 'Red cards', 'count'], ['saves', 'Saves', 'count'],
  ['bonus', 'Bonus', 'FPL points'], ['bps', 'Bonus Points System', 'FPL index'], ['influence', 'Influence', 'FPL index'],
  ['creativity', 'Creativity', 'FPL index'], ['threat', 'Threat', 'FPL index'], ['ict_index', 'ICT Index', 'FPL index'],
  ['clearances_blocks_interceptions', 'Clearances, blocks and interceptions', 'count'], ['recoveries', 'Recoveries', 'count'],
  ['tackles', 'Tackles', 'count'], ['defensive_contribution', 'Defensive Contribution', 'count'],
  ['starts', 'Game(s) Started', 'count'], ['expected_goals', 'Expected Goals', 'xG'],
  ['expected_assists', 'Expected Assists', 'xG'], ['expected_goal_involvements', 'Expected Goal Involvements', 'xG'],
  ['expected_goals_conceded', 'Expected Goals Conceded', 'xG'],
]

export function makeProfile(player: PlayerSummary, over: Partial<ProfileResponse> = {}): ProfileResponse {
  const season_stats: SeasonStat[] = CATALOGUE.map(([metric_id, label, unit], i) => ({
    metric_id, label, unit,
    total: metric_id === 'minutes' ? player.minutes : { value: unit === 'xG' ? 1.234 : unit === 'FPL index' ? 45.6 : i, state: 'recorded' },
    per_90: metric_id === 'minutes' ? { value: null, state: 'undefined' } : { value: 0.5, state: 'recorded' },
  }))
  return {
    meta: META, player,
    period: { kind: 'current_season', season: '2026/27', from_gameweek: 1, to_gameweek: 2 },
    appearances: { value: 2, state: 'recorded' },
    season_stats, percentiles: [], market: MARKET,
    notices: [],
    ...over,
  }
}

const INSIGHT_MODEL = { model_version: '1.0', created_utc: '2026-08-29T06:30:00Z', dataset_version: '1', data_gameweek: 2, age_hours: 5, stale: false }

export function makePercentiles(player: PlayerSummary, over: Partial<PercentilesResponse> = {}): PercentilesResponse {
  const item = (metric_id: string, label: string, per_90: number, lower: number, equal: number, text: string) => ({
    metric_id, label, per_90, percentile: 50, pool_size: 12, others: 11, lower, equal, small_pool: true, text,
  })
  return {
    meta: META, player_id: player.player_id, position: player.position, status: 'ok', reason: null,
    model: { name: 'position-percentiles', ...INSIGHT_MODEL }, min_minutes: 900, pool_size: 12,
    items: [
      item('tackles', 'Tackles', 2.5, 8, 0, '2.50 tackles per 90: more than 8 of the 11 other midfielders with 900+ minutes (percentile 71 in this group).'),
      item('goals_scored', 'Goals scored', 0, 0, 3, 'No goals so far; 3 of the 11 other midfielders with 900+ minutes also have none.'),
    ],
    withheld: [{ metric_id: 'red_cards', label: 'Red cards', reason: 'fewer than 50% of the pool have any' }],
    notices: [{ code: 'percentile_meaning', message: 'It is not a rating, and percentiles are never combined.' }],
    ...over,
  }
}

export function makeForecast(player: PlayerSummary, over: Partial<ForecastResponse> = {}): ForecastResponse {
  return {
    meta: META, player_id: player.player_id, position: player.position, status: 'ok', reason: null,
    model: { name: 'forecast', ...INSIGHT_MODEL }, origin_gameweek: 2, gameweeks: [3, 4, 5], coverage: 0.8,
    minutes: { value: 210.4, low: 120, high: 270 },
    per_90: [
      { metric_id: 'expected_goals', label: 'Expected Goals', value: 0.21, low: 0.05, high: 0.48 },
      { metric_id: 'expected_assists', label: 'Expected Assists', value: 0.11, low: null, high: null },
    ],
    plays: [{ gameweek: 3, probability: 0.934 }, { gameweek: 4, probability: 0.997 }, { gameweek: 5, probability: 0.004 }],
    notices: [{ code: 'forecast_ranges', message: 'Each range is calibrated to hold about 8 in 10 outcomes.' }],
    ...over,
  }
}

const SIM_NOTICES = [
  { code: 'statistical_resemblance', message: 'Scores measure statistical resemblance in this season\'s per-90 output.' },
  { code: 'no_role_information', message: 'The data has no positional or tactical role information.' },
  { code: 'experimental_configuration', message: 'The similarity configuration is experimental and provisional.' },
]

/** A synthetic similarity list for `query`: `count` candidates with rising distances. */
export function makeSimilar(query: PlayerSummary, count: number, over: Partial<SimilarResponse> = {}): SimilarResponse {
  const results = Array.from({ length: count }, (_, i) => ({
    rank: i + 1,
    player: makePlayer({ player_id: String(100 + i), display_name: `Match ${i + 1}`, minutes: { value: 1500, state: 'recorded' } }),
    score: 0.5 + i * 0.25,
    below_validated_minutes: false,
    explanation: {
      matches_on: ['Tackles per 90: 1.00 vs 1.05 (almost identical)'],
      differs_on: i === 0 ? [] : ['Recoveries per 90: 4.00 vs 6.00 (candidate higher; 60% of the difference)'],
    },
    contributions: [
      { metric_id: 'recoveries', label: 'Recoveries', query_value: { value: 4, state: 'recorded' as const }, candidate_value: { value: 6, state: 'recorded' as const }, contribution: 0.6 },
      { metric_id: 'tackles', label: 'Tackles', query_value: { value: 1, state: 'recorded' as const }, candidate_value: { value: 1.05, state: 'recorded' as const }, contribution: 0.4 },
    ],
  }))
  return {
    meta: { ...META, similarity_configuration_version: 'experimental-b0-v1' },
    configuration_status: 'EXPERIMENTAL: provisional configuration, not formally approved',
    query_player: query,
    status: 'ok',
    abstention_reason: null,
    pool: { position: query.position, eligible_candidates: 54, min_minutes: 900, validated_min_minutes: 900,
      features: ['tackles', 'recoveries'], features_dropped: [], excluded_missing_data: 0, filters_applied: [] },
    results,
    confidence: { category: 'normal', reasons: [] },
    notices: [...SIM_NOTICES, { code: 'score_is_distance', message: 'The score is a distance: lower means more similar.' }],
    ...over,
  }
}

/** The same player's list from the larger pool: always low confidence. */
export function makeExtended(query: PlayerSummary, count: number): SimilarResponse {
  const base = makeSimilar(query, count)
  return {
    ...base,
    pool: { ...base.pool!, min_minutes: 450, eligible_candidates: 80 },
    confidence: { category: 'low', reasons: ['minimum minutes set to 450: only 900+ was validated'] },
  }
}

export function makeAbstained(query: PlayerSummary): SimilarResponse {
  return makeSimilar(query, 0, {
    status: 'abstained',
    abstention_reason: { code: 'insufficient_reference_minutes', message: `${query.display_name} has played 300 minutes, below the 900-minute threshold in use; a lower threshold (down to 450) gives a low-confidence list` },
    pool: { position: query.position, eligible_candidates: null, min_minutes: 900, validated_min_minutes: 900,
      features: [], features_dropped: [], excluded_missing_data: 0, filters_applied: [] },
    confidence: { category: null, reasons: [] },
    notices: SIM_NOTICES,
  })
}

/** Like the API: the one highest value leads; none for minutes, ties and missing values. */
function lead(profiles: ProfileResponse[], i: number, basis: Basis): string | null {
  const values = profiles.map((p) => p.season_stats[i][basis].value)
  if (profiles[0].season_stats[i].metric_id === 'minutes' || values.includes(null)) return null
  const top = Math.max(...(values as number[]))
  return values.filter((v) => v === top).length === 1 ? profiles[values.indexOf(top)].player.player_id : null
}

/** A comparison built from synthetic profiles, like backend/api/comparison.py. */
export function makeComparison(profiles: ProfileResponse[]): ComparisonResponse {
  const first = profiles[0].season_stats
  return {
    meta: META,
    players: profiles.map((p) => p.player),
    period: profiles[0].period,
    metrics: first.map((stat, i) => ({
      lower_leads: stat.metric_id === 'yellow_cards',
      leader_total: lead(profiles, i, 'total'), leader_per_90: lead(profiles, i, 'per_90'),
      metric_id: stat.metric_id, label: stat.label, unit: stat.unit,
      values: profiles.map((p) => ({
        player_id: p.player.player_id, total: p.season_stats[i].total, per_90: p.season_stats[i].per_90,
        percentile: { value: null, state: 'undefined' as const },
      })),
    })),
    comparability: new Set(profiles.map((p) => p.player.position)).size > 1
      ? [{ code: 'different_position_groups', player_ids: profiles.map((p) => p.player.player_id),
          message: 'The players are in different position groups.' }]
      : [],
    notices: [
      { code: 'descriptive_comparison', message: 'A lead means being ahead on that one statistic. It does not rate the players overall.' },
      { code: 'percentiles_not_available', message: 'Position-relative percentiles are not available yet.' },
    ],
  }
}
