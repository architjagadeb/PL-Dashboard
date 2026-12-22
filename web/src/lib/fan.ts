/** The statistics a fan sees first; scout mode shows all of them. */
export const FAN_METRICS = new Set([
  'goals_scored', 'assists', 'expected_goals', 'expected_assists', 'clean_sheets', 'saves', 'tackles', 'recoveries', 'yellow_cards',
])

const RULES = new Intl.PluralRules('en-GB', { type: 'ordinal' })
const SUFFIX: Record<string, string> = { one: 'st', two: 'nd', few: 'rd', other: 'th' }
export const ordinal = (n: number) => `${n}${SUFFIX[RULES.select(n)]}`
