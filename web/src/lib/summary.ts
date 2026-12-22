import type { PercentilesResponse, ProfileResponse } from '@/api/types'
import { formatNumber } from '@/lib/format'
import { POSITION_PLURAL } from '@/lib/labels'

const LOW_MINUTES = 900
const HIGH = 80
const LOW = 20
const MOST = 3

/** Fan wording for the statistics percentiles are given for; more of these is simply more. */
const WORDS: Record<string, string> = {
  goals_scored: 'goals', assists: 'assists', expected_goals: 'the quality of chances taken (xG)',
  expected_assists: 'the chances created for others (xA)', tackles: 'tackles', recoveries: 'winning the ball back',
  clearances_blocks_interceptions: 'clearances, blocks and interceptions', saves: 'saves', yellow_cards: 'yellow cards',
}

export function listWords(words: string[]): string {
  return words.length < 2 ? words.join('') : `${words.slice(0, -1).join(', ')} and ${words[words.length - 1]}`
}

export const count = (n: number, one: string, many = `${one}s`) => `${n === 0 ? 'no' : formatNumber(n)} ${n === 1 ? one : many}`

/**
 * The season in a few plain sentences, each one a recorded fact. A sentence whose figures are missing
 * is left out, never written as a zero.
 */
export function plainSummary(profile: ProfileResponse, percentiles?: PercentilesResponse): string[] {
  const name = profile.player.display_name
  const total = (id: string) => {
    const s = profile.season_stats.find((x) => x.metric_id === id)?.total
    return s?.state === 'recorded' ? s.value : null
  }
  const minutes = total('minutes')
  const games = profile.appearances.value
  if (minutes === 0 || games === 0) return [`${name} has not played in the league this season.`]
  const out: string[] = []
  const inGames = games === null ? '' : ` in ${count(games, 'appearance')}`

  const goals = total('goals_scored')
  const assists = total('assists')
  const sheets = total('clean_sheets')
  const saves = total('saves')
  if (profile.player.position === 'GKP') {
    if (saves !== null && sheets !== null) out.push(`${name} has made ${count(saves, 'save')} and kept ${count(sheets, 'clean sheet')}${inGames}.`)
  } else if (goals !== null && assists !== null) {
    const both = goals + assists
    const pace = both > 1 && minutes !== null ? ` That is a goal or an assist every ${formatNumber(Math.round(minutes / both))} minutes.` : ''
    out.push(`${name} has ${count(goals, 'goal')} and ${count(assists, 'assist')}${inGames}.${pace}`)
    if (profile.player.position === 'DEF' && sheets !== null) out.push(`The team kept ${count(sheets, 'clean sheet')} with ${name} on the pitch.`)
  }

  const xg = total('expected_goals')
  if (profile.player.position !== 'GKP' && goals !== null && xg !== null && (goals > 0 || xg >= 1)) {
    const gap = goals - xg
    const worth = `Those chances were worth about ${formatNumber(xg, 1)} goals`
    out.push(Math.abs(gap) < 1 ? `${worth}, so the finishing is about as expected.`
      : gap > 0 ? `${worth}, so that is ${formatNumber(gap, 1)} more than expected.`
        : `${worth}, so that is ${formatNumber(-gap, 1)} fewer than expected.`)
  }

  if (percentiles?.status === 'ok') {
    const named = percentiles.items.filter((i) => WORDS[i.metric_id])
    const high = named.filter((i) => i.percentile >= HIGH && i.per_90 > 0).sort((a, b) => b.percentile - a.percentile).slice(0, MOST)
    const low = named.filter((i) => i.percentile <= LOW).sort((a, b) => a.percentile - b.percentile).slice(0, MOST)
    const group = `regular ${POSITION_PLURAL[percentiles.position]}`
    const words = (items: typeof named) => listWords(items.map((i) => WORDS[i.metric_id]))
    if (high.length) out.push(`Minute for minute against other ${group}, ${name} is among the highest for ${words(high)}.`)
    if (low.length) out.push(`${high.length ? `${name} is` : `Minute for minute against other ${group}, ${name} is`} among the lowest for ${words(low)}.`)
  }
  if (minutes !== null && minutes < LOW_MINUTES) out.push(`That is from only ${formatNumber(minutes)} minutes, so it can change quickly.`)
  return out
}
