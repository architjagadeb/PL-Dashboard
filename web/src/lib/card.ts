import type { PercentilesResponse, Position, ProfileResponse } from '@/api/types'
import { formatNumber } from '@/lib/format'
import { POSITION_LABEL } from '@/lib/labels'
import { totalDecimals } from '@/lib/stat-groups'

export const CARD_SIZE = { width: 1080, height: 1350 }
const BARS = 4

export interface CardData {
  name: string
  line: string
  facts: { label: string; value: string }[]
  bars: { label: string; percentile: number }[]
  barsTitle: string
  footer: string
}

const FACTS: Record<Position, [string, string][]> = {
  GKP: [['saves', 'Saves'], ['clean_sheets', 'Clean sheets'], ['penalties_saved', 'Penalties saved'], ['minutes', 'Minutes']],
  DEF: [['clean_sheets', 'Clean sheets'], ['tackles', 'Tackles'], ['goals_scored', 'Goals'], ['assists', 'Assists']],
  MID: [['goals_scored', 'Goals'], ['assists', 'Assists'], ['expected_goals', 'xG'], ['tackles', 'Tackles']],
  FWD: [['goals_scored', 'Goals'], ['assists', 'Assists'], ['expected_goals', 'xG'], ['minutes', 'Minutes']],
}
const SHORT: Record<string, string> = {
  goals_scored: 'Goals', assists: 'Assists', expected_goals: 'xG', expected_assists: 'xA', tackles: 'Tackles',
  recoveries: 'Recoveries', clearances_blocks_interceptions: 'Clearances, blocks, int.', saves: 'Saves',
}

/** What the card says. No crest, photo or overall rating; a missing figure is a dash, never a zero. */
export function cardData(profile: ProfileResponse, percentiles?: PercentilesResponse): CardData {
  const { player, period } = profile
  const items = percentiles?.status === 'ok' ? percentiles.items.filter((i) => SHORT[i.metric_id]) : []
  return {
    name: player.display_name,
    line: `${player.club.name}, ${POSITION_LABEL[player.position].toLowerCase()}${player.age.value === null ? '' : `, ${player.age.value}`}`,
    facts: FACTS[player.position].map(([id, label]) => {
      const s = profile.season_stats.find((x) => x.metric_id === id)
      const value = s?.total.state === 'recorded' && s.total.value !== null ? formatNumber(s.total.value, totalDecimals(s.unit)) : '–'
      return { label, value }
    }),
    bars: [...items].sort((a, b) => b.percentile - a.percentile).slice(0, BARS)
      .map((i) => ({ label: SHORT[i.metric_id], percentile: Math.round(i.percentile) })),
    barsTitle: `Highest percentiles per 90 among ${(percentiles?.min_minutes ?? 900)}+ minute ${POSITION_LABEL[player.position].toLowerCase()}s`,
    footer: `${period.season}${period.to_gameweek ? ` to gameweek ${period.to_gameweek}` : ''}. Data: Fantasy Premier League`,
  }
}

/** The card in words, for screen readers. */
export const cardText = (d: CardData) =>
  `Player card. ${d.name}, ${d.line}. ${d.facts.map((f) => `${f.label} ${f.value}`).join(', ')}.${
    d.bars.length ? ` ${d.barsTitle}: ${d.bars.map((b) => `${b.label} ${b.percentile}`).join(', ')}.` : ''} ${d.footer}.`

export const cardFileName = (name: string) =>
  `${name.normalize('NFKD').replace(/\p{M}/gu, '').replace(/[^\w]+/g, '-').replace(/^-|-$/g, '').toLowerCase() || 'player'}-card.png`

/** Draws the card at full size. The colours come from the page's own tokens. */
export function drawCard(ctx: CanvasRenderingContext2D, d: CardData, token: (name: string) => string) {
  const { width: w, height: h } = CARD_SIZE
  const x = 80
  const inner = w - x * 2
  const font = (size: number, weight = 500) => { ctx.font = `${weight} ${size}px "Geist Variable", sans-serif` }
  /** The largest size up to `size` at which the text fits. */
  const fit = (text: string, size: number, room: number, weight = 500) => {
    let s = size
    font(s, weight)
    while (s > 24 && ctx.measureText(text).width > room) font(s -= 4, weight)
  }

  ctx.fillStyle = token('--background')
  ctx.fillRect(0, 0, w, h)
  ctx.strokeStyle = token('--border')
  ctx.lineWidth = 3
  // The end of a pitch, faint, in the space above the name.
  ctx.strokeRect(w - 460, -40, 380, 160)
  ctx.strokeRect(w - 360, -40, 180, 90)
  ctx.beginPath()
  ctx.arc(w - 270, 84, 70, Math.PI * 0.17, Math.PI * 0.83)
  ctx.stroke()

  ctx.textBaseline = 'alphabetic'
  ctx.textAlign = 'left'
  ctx.fillStyle = token('--foreground')
  fit(d.name, 168, inner)
  ctx.fillText(d.name, x, 300)
  ctx.fillStyle = token('--ink-2')
  fit(d.line, 44, inner, 400)
  ctx.fillText(d.line, x, 372)
  ctx.fillStyle = token('--primary')
  ctx.fillRect(x, 420, 120, 8)

  d.facts.forEach((f, i) => {
    const cx = x + (i % 2) * (inner / 2)
    const cy = 565 + Math.floor(i / 2) * 200
    ctx.fillStyle = token('--foreground')
    fit(f.value, 128, inner / 2 - 40)
    ctx.fillText(f.value, cx, cy)
    ctx.fillStyle = token('--muted-foreground')
    font(36, 400)
    ctx.fillText(f.label, cx, cy + 60)
  })

  if (d.bars.length) {
    ctx.fillStyle = token('--muted-foreground')
    fit(d.barsTitle, 30, inner, 400)
    ctx.fillText(d.barsTitle, x, 926)
    d.bars.forEach((b, i) => {
      const y = 996 + i * 62
      ctx.fillStyle = token('--ink-2')
      fit(b.label, 34, 290, 400)
      ctx.fillText(b.label, x, y)
      ctx.fillStyle = token('--muted')
      ctx.fillRect(x + 310, y - 22, inner - 410, 18)
      ctx.fillStyle = token('--bar')
      ctx.fillRect(x + 310, y - 22, (inner - 410) * (b.percentile / 100), 18)
      ctx.fillStyle = token('--foreground')
      font(36)
      ctx.textAlign = 'right'
      ctx.fillText(String(b.percentile), x + inner, y)
      ctx.textAlign = 'left'
    })
  }
  ctx.fillStyle = token('--muted-foreground')
  fit(d.footer, 28, inner - 260, 400)
  ctx.fillText(d.footer, x, h - 64)
  ctx.textAlign = 'right'
  ctx.fillStyle = token('--foreground')
  font(28)
  ctx.fillText('PL-Dashboard', x + inner, h - 64)
  ctx.textAlign = 'left'
}
