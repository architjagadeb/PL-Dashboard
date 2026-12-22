import type { ProfileResponse, StatValue } from '@/api/types'
import { POSITION_LABEL } from '@/lib/labels'
import { NOT_PER_90 } from '@/lib/stat-groups'

/** One CSV cell. Text a spreadsheet would run as a formula gets a leading apostrophe. */
function cell(value: string | number | null): string {
  if (value === null) return ''
  if (typeof value === 'number') return String(value)
  const safe = /^[=+\-@\t\r]/.test(value) ? `'${value}` : value
  return /[",\n\r]/.test(safe) ? `"${safe.replaceAll('"', '""')}"` : safe
}

const figure = (s: StatValue) => (s.state === 'recorded' ? s.value : null)

/** Players as CSV: who they are, then every season statistic, total and per 90. Missing is empty, never 0. */
export function playersCsv(profiles: ProfileResponse[]): string {
  if (profiles.length === 0) return ''
  const stats = profiles[0].season_stats.filter((s) => s.metric_id !== 'minutes')
  const header = ['Player', 'First name', 'Last name', 'Club', 'Position', 'Age', 'Fantasy price (£m)', 'Owned by (%)', 'Season',
    'To gameweek', 'Appearances', 'Minutes', ...stats.flatMap((s) => (NOT_PER_90.has(s.metric_id) ? [s.label] : [s.label, `${s.label} per 90`]))]
  const rows = profiles.map(({ player: p, market, period, appearances, season_stats }) => {
    const by = new Map(season_stats.map((s) => [s.metric_id, s]))
    return [p.display_name, p.first_name ?? null, p.last_name ?? null, p.club.name, POSITION_LABEL[p.position], figure(p.age), figure(market.price),
      figure(market.selected_by), period.season, period.to_gameweek, figure(appearances), figure(p.minutes),
      ...stats.flatMap((s) => {
        const mine = by.get(s.metric_id)
        return [mine ? figure(mine.total) : null, mine ? figure(mine.per_90) : null]
      })]
  })
  // The mark at the start makes Excel read accents correctly.
  return `\uFEFF${[header, ...rows].map((r) => r.map(cell).join(',')).join('\r\n')}\r\n`
}

export function saveFile(content: string, name: string, type: string) {
  const url = URL.createObjectURL(new Blob([content], { type }))
  const a = document.createElement('a')
  a.href = url
  a.download = name
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
