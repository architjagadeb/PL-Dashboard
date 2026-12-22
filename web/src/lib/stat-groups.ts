/**
 * Presentation-only grouping of the API's season statistics (DESIGN.md, profile). It never adds or
 * removes a statistic: any code not listed here is shown under "Other", in the API's order.
 */
export interface StatGroup {
  id: string
  title: string
  note?: string
  codes: string[]
}

export const STAT_GROUPS: StatGroup[] = [
  { id: 'playing-time', title: 'Playing time', codes: ['minutes', 'starts'] },
  {
    id: 'attacking', title: 'Attacking',
    codes: ['goals_scored', 'assists', 'expected_goals', 'goals_minus_expected', 'expected_assists', 'expected_goal_involvements', 'penalties_missed'],
  },
  {
    id: 'defending', title: 'Defending',
    codes: ['clean_sheets', 'goals_conceded', 'expected_goals_conceded', 'tackles', 'recoveries',
      'clearances_blocks_interceptions', 'defensive_contribution', 'own_goals'],
  },
  { id: 'goalkeeping', title: 'Goalkeeping', codes: ['saves', 'penalties_saved'] },
  { id: 'discipline', title: 'Discipline', codes: ['yellow_cards', 'red_cards'] },
  {
    id: 'fpl', title: 'FPL scoring indices',
    note: 'Measures the data provider computes for its fantasy game, not counts of match events.',
    codes: ['bonus', 'bps', 'influence', 'creativity', 'threat', 'ict_index'],
  },
]

/** Splits items into the groups above, keeping the API's order within each; unknown codes go to "Other". */
export function groupStats<T extends { metric_id: string }>(items: T[]): { group: StatGroup; items: T[] }[] {
  const known = new Set(STAT_GROUPS.flatMap((g) => g.codes))
  const groups = STAT_GROUPS.map((group) => ({ group, items: items.filter((i) => group.codes.includes(i.metric_id)) }))
  const other = items.filter((i) => !known.has(i.metric_id))
  if (other.length) groups.push({ group: { id: 'other', title: 'Other', codes: [] }, items: other })
  return groups.filter((g) => g.items.length > 0)
}

/** Decimal places for a season total, by unit: xG to 2, FPL indices to 1, counts as whole numbers. */
export function totalDecimals(unit: string): number | undefined {
  if (unit === 'xG') return 2
  if (unit === 'FPL index') return 1
  return undefined
}

/** Per-90 values always show two decimals. */
export const PER_90_DECIMALS = 2

/** Statistics whose per-90 value is not meaningful (backend/api/profile.py NOT_PER_90). */
export const NOT_PER_90 = new Set(['minutes'])
