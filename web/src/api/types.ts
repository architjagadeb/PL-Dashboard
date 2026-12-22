// Types for the local PL-Dashboard API (backend/api/schemas.py, API_DESIGN.md sections 4 and 5).
// Hand-written: the API is small, and openapi-typescript does not support TypeScript 7 yet.

export type State = 'recorded' | 'missing' | 'not_recorded' | 'undefined'
export type Position = 'GKP' | 'DEF' | 'MID' | 'FWD'

/** A value with its state: `value` is null unless `state` is `recorded` (A-2). */
export interface StatValue {
  value: number | null
  state: State
}

export interface Meta {
  dataset_version: string
  data_as_of: string
  latest_final_gameweek: number | null
  metric_definitions_version: string
}

export interface Club {
  club_id: string
  name: string
  short_name: string
}

export interface PlayerSummary {
  player_id: string
  display_name: string
  first_name: string
  last_name: string
  club: Club
  position: Position
  age: StatValue
  minutes: StatValue
  lifecycle_status: 'active' | 'inactive'
  availability: string | null
}

export interface Notice {
  code: string
  message: string
}

export interface Period {
  kind: 'current_season' | 'past_season' | 'gameweek_range'
  season: string
  from_gameweek: number | null
  to_gameweek: number | null
}

export type Basis = 'total' | 'per_90'
export type Order = 'asc' | 'desc'

/** Fantasy price (millions of pounds) and the percentage of managers who own the player. */
export interface Market {
  price: StatValue
  selected_by: StatValue
}

export interface DirectoryItem extends PlayerSummary {
  market: Market
  /** The statistics asked for with `column`, in that order. */
  stats: { metric_id: string; total: StatValue; per_90: StatValue }[]
}

export interface DirectoryResponse {
  meta: Meta
  total: number
  excluded_missing_count: number
  items: DirectoryItem[]
  empty_reason: Notice | null
}

export interface DirectoryQuery {
  q?: string
  position?: Position[]
  club?: string[]
  include_inactive?: boolean
  sort?: string
  order?: Order
  basis?: Basis
  min_minutes?: number
  age_min?: number
  age_max?: number
  price_max?: number
  column?: string[]
  /** `metric_id:number`, on `basis`. */
  stat_min?: string[]
  limit?: number
  offset?: number
}

export interface SeasonStat {
  metric_id: string
  label: string
  unit: string
  total: StatValue
  per_90: StatValue
}

export interface ProfileResponse {
  meta: Meta
  player: PlayerSummary
  period: Period
  appearances: StatValue
  season_stats: SeasonStat[]
  percentiles: unknown[]
  market: Market
  notices: Notice[]
}

export interface Contribution {
  metric_id: string
  label: string
  query_value: StatValue
  candidate_value: StatValue
  contribution: number
}

export interface SimilarResult {
  rank: number
  player: PlayerSummary
  /** Distance: lower means more similar. Not a percentage or probability. */
  score: number
  below_validated_minutes: boolean
  explanation: { matches_on: string[]; differs_on: string[] }
  contributions: Contribution[]
}

export interface SimilarResponse {
  meta: Meta & { similarity_configuration_version: string }
  configuration_status: string
  query_player: PlayerSummary
  status: 'ok' | 'abstained'
  abstention_reason: { code: string; message: string } | null
  pool: {
    position: string
    eligible_candidates: number | null
    min_minutes: number
    validated_min_minutes: number
    features: string[]
    features_dropped: string[]
    excluded_missing_data: number
    filters_applied: string[]
  } | null
  results: SimilarResult[]
  confidence: { category: 'normal' | 'low' | null; reasons: string[] }
  notices: Notice[]
}

export interface NextItem {
  player: PlayerSummary
  /** Place among everyone compared with the star, at any age. */
  overall_rank: number
  /** In the closest quarter. */
  close: boolean
  alike_on: string[]
  differs_on: string
  differs_higher: boolean
}

/** GET /players/{id}/next: the young players closest to a star. */
export interface NextResponse {
  meta: Meta & { similarity_configuration_version: string }
  star: PlayerSummary
  status: 'ok' | 'abstained'
  reason: string | null
  age_max: number
  min_minutes: number
  others: number
  young: number
  unknown_age: number
  items: NextItem[]
}

/** GET /similar/options: what the "Include players with fewer minutes" switch would use. */
export interface SimilarOptions {
  meta: Meta
  default_min_minutes: number
  opt_in_min_minutes: number
  floor_min_minutes: number
  final_gameweeks: number
  /** False once the opt-in threshold reaches the default: the switch would change nothing. */
  available: boolean
  description: string
}

export interface ComparedMetric {
  metric_id: string
  label: string
  unit: string
  values: { player_id: string; total: StatValue; per_90: StatValue; percentile: StatValue }[]
  /** The lower value leads (cards, goals conceded, …). */
  lower_leads: boolean
  /** The one player ahead; null for a tie, a missing value, or a statistic with no meaningful lead. */
  leader_total: string | null
  leader_per_90: string | null
}

export interface ComparisonResponse {
  meta: Meta
  players: PlayerSummary[]
  period: Period
  metrics: ComparedMetric[]
  comparability: { code: string; player_ids: string[]; message: string }[]
  notices: Notice[]
}

export interface ReferenceResponse {
  meta: Meta
  clubs: Club[]
  positions: { code: Position; label: string }[]
  metrics: MetricOption[]
}

/** A statistic players can be sorted, filtered and ranked by. */
export interface MetricOption {
  metric_id: string
  label: string
  unit: string
  per_90: boolean
}

export interface GameweekItem {
  gameweek: number
  status: 'played' | 'did_not_play' | 'no_match'
  /** Two in a double gameweek. */
  matches: { opponent: string; venue: 'home' | 'away' }[]
  /** By metric_id; empty unless played, and null where the data is missing. */
  values: Record<string, number | null>
}

/** GET /players/{id}/gameweeks */
export interface GameweeksResponse {
  meta: Meta
  player_id: string
  period: Period
  metrics: MetricOption[]
  items: GameweekItem[]
}

export interface PlayerType {
  /** A letter, largest type first; never a role or a grade. */
  id: string
  players: number
  /** `difference` is from the whole group's mean, in standard deviations. */
  statistics: { metric_id: string; label: string; per_90: number; group_per_90: number; difference: number }[]
}

/** GET /types: a position's player types, or why it has none. */
export interface TypesResponse {
  meta: Meta
  position: Position
  status: 'ok' | 'not_offered' | 'unavailable'
  reason: string | null
  model: InsightModel | null
  min_minutes: number | null
  pool_size: number | null
  checks: { refit: number; halves: number; halves_players: number; min_refit: number; min_halves: number } | null
  types: PlayerType[]
  /** player_id to its share of each type, in the order of `types`. */
  members: Record<string, number[]>
  notices: Notice[]
}

export interface LeadersQuery {
  metric: string
  basis?: Basis
  order?: Order
  position?: Position[]
  /** The latest N final gameweeks; the season when left out. */
  window?: number
  min_minutes?: number
  limit?: number
}

/** GET /leaders: one statistic, one order. */
export interface LeadersResponse {
  meta: Meta
  metric: MetricOption
  basis: Basis
  order: Order
  period: Period
  min_minutes: number
  ranked: number
  items: { place: number; player: PlayerSummary; value: StatValue; minutes: number }[]
}

/** GET /lookup/players (API_DESIGN 5.5): unknown IDs are listed, not an error. */
export interface LookupResponse {
  meta: Meta
  found: PlayerSummary[]
  not_found: string[]
}

/** Which insight artifact answered, and whether it predates the data being served (Stage 7). */
export interface InsightModel {
  name: string
  model_version: string
  created_utc: string
  dataset_version: string
  data_gameweek: number
  age_hours: number
  stale: boolean
}

export interface PercentileItem {
  metric_id: string
  label: string
  per_90: number
  percentile: number
  pool_size: number
  /** The other players in the pool (pool_size - 1), and how many have a lower or the same value. */
  others: number
  lower: number
  equal: number
  small_pool: boolean
  /** The approved wording: where the player sits in the group, never quality. */
  text: string
}

export interface PercentilesResponse {
  meta: Meta
  player_id: string
  position: Position
  status: 'ok' | 'not_in_pool' | 'unavailable'
  reason: string | null
  model: InsightModel | null
  min_minutes: number | null
  pool_size: number | null
  items: PercentileItem[]
  withheld: { metric_id: string; label: string; reason: string }[]
  notices: Notice[]
}

/** A forecast with its calibrated range; the bounds are null when it could not be calibrated. */
export interface ForecastRange {
  value: number
  low: number | null
  high: number | null
}

export interface ForecastResponse {
  meta: Meta
  player_id: string
  position: Position
  status: 'ok' | 'not_forecast' | 'unavailable'
  reason: string | null
  model: InsightModel | null
  origin_gameweek: number | null
  gameweeks: number[]
  coverage: number | null
  /** Total over all the gameweeks. */
  minutes: ForecastRange | null
  per_90: (ForecastRange & { metric_id: string; label: string })[]
  plays: { gameweek: number; probability: number }[]
  notices: Notice[]
}

/** RFC 9457 problem details (API_DESIGN 7). */
export interface Problem {
  type: string
  title: string
  status: number
  detail: string
  code: string
  errors?: { location: string; field: string; message: string }[]
  unknown_ids?: string[]
}
