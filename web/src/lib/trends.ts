import type { GameweekItem, StatValue } from '@/api/types'

export const RECENT = 5

/** The metric over some gameweeks, per 90 minutes. One missing value makes it missing, never lower. */
export function rate(items: GameweekItem[], metric: string): StatValue {
  const played = items.filter((i) => i.status === 'played')
  const minutes = played.map((i) => i.values.minutes ?? null)
  const values = played.map((i) => i.values[metric] ?? null)
  if (minutes.includes(null) || values.includes(null)) return { value: null, state: 'missing' }
  const total = (xs: (number | null)[]) => xs.reduce<number>((a, b) => a + (b ?? 0), 0)
  const time = total(minutes)
  return time > 0 ? { value: (total(values) / time) * 90, state: 'recorded' } : { value: null, state: 'undefined' }
}

export const matchWords = (item: GameweekItem) =>
  item.matches.map((m) => `${m.opponent} ${m.venue}`).join(' and ')

export const statusWords = (item: GameweekItem) =>
  item.status === 'no_match' ? 'No match' : item.status === 'did_not_play' ? 'Did not play' : null
