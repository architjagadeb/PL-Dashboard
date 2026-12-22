import type { PercentilesResponse, Position, ProfileResponse } from '@/api/types'
import { formatNumber } from '@/lib/format'
import { POSITION_LABEL, POSITION_PLURAL } from '@/lib/labels'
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

export interface Headline { value: string; label: string; note: string }

/**
 * The one figure beside a player's name: their highest percentile, or a season total when there are no
 * percentiles. It names its statistic and who it is measured against, so it cannot pass for a rating.
 */
export function headline(profile: ProfileResponse, percentiles?: PercentilesResponse): Headline | null {
  const plural = POSITION_PLURAL[profile.player.position]
  if (percentiles?.status === 'ok') {
    const best = percentiles.items.filter((i) => SHORT[i.metric_id] && i.per_90 > 0).sort((a, b) => b.percentile - a.percentile)[0]
    if (best) {
      return {
        value: String(Math.round(best.percentile)),
        label: `Percentile for ${best.label.toLowerCase()} per 90`,
        note: `The highest of this player’s percentiles, among ${plural} with ${percentiles.min_minutes}+ minutes.`,
      }
    }
  }
  const facts = cardData(profile).facts.filter((f) => f.value !== '–')
  const fact = facts.find((f) => f.value !== '0') ?? facts[0]
  return fact ? { value: fact.value, label: fact.label, note: 'Season total. There are no percentiles for this player yet.' } : null
}

/** The card in words, for screen readers. */
export const cardText = (d: CardData) =>
  `Player card. ${d.name}, ${d.line}. ${d.facts.map((f) => `${f.label} ${f.value}`).join(', ')}.${
    d.bars.length ? ` ${d.barsTitle}: ${d.bars.map((b) => `${b.label} ${b.percentile}`).join(', ')}.` : ''} ${d.footer}.`

export const cardFileName = (name: string) =>
  `${name.normalize('NFKD').replace(/\p{M}/gu, '').replace(/[^\w]+/g, '-').replace(/^-|-$/g, '').toLowerCase() || 'player'}-card.png`

/** Draws the card at full size: the name crossing onto the field, as on the profile. The colours are the page's own tokens. */
export function drawCard(ctx: CanvasRenderingContext2D, d: CardData, token: (name: string) => string) {
  const { width: w, height: h } = CARD_SIZE
  const x = 72
  const inner = w - x * 2
  const font = (size: number, weight = 400) => { ctx.font = `${weight} ${size}px "Radio Canada Variable", sans-serif` }
  const display = (size: number) => { ctx.font = `700 ${size}px "Radio Canada Big Variable", sans-serif` }
  /** The largest size up to `size` at which the text fits. */
  const fit = (text: string, size: number, room: number, set: (s: number) => void) => {
    let s = size
    set(s)
    while (s > 22 && ctx.measureText(text).width > room) set(s -= 2)
    return s
  }
  const size = fit(d.name, 300, inner, display)
  // The field starts inside the name, however short, but leaves the figures under it their room.
  const field = { x: Math.max(500, Math.min(620, x + ctx.measureText(d.name).width * 0.8)), h: 800 }
  const ink = token('--foreground')
  const paper = token('--field-ink')

  ctx.textBaseline = 'alphabetic'
  ctx.textAlign = 'left'
  ctx.fillStyle = token('--background')
  ctx.fillRect(0, 0, w, h)
  ctx.fillStyle = token('--field')
  ctx.fillRect(field.x, 0, w - field.x, field.h)

  // The name twice, each clipped to its own ground, so a letter on the edge changes colour inside itself.
  display(size)
  const nameY = 90 + size * 0.8
  for (const [left, width, colour] of [[0, field.x, ink], [field.x, w - field.x, paper]] as const) {
    ctx.save()
    ctx.beginPath()
    ctx.rect(left, 0, width, h)
    ctx.clip()
    ctx.fillStyle = colour
    ctx.fillText(d.name, x, nameY)
    ctx.restore()
  }
  ctx.fillStyle = token('--ink-2')
  // The line about the player wraps at its commas, inside the paper side.
  font(38)
  let lineY = nameY + 72
  let line = ''
  for (const part of d.line.split(/(?<=,) /)) {
    if (line && ctx.measureText(`${line} ${part}`).width > field.x - x - 40) {
      ctx.fillText(line, x, lineY)
      lineY += 50
      line = part
    } else line = line ? `${line} ${part}` : part
  }
  ctx.fillText(line, x, lineY)

  const [first, ...rest] = d.facts
  const fx = field.x + 48
  ctx.fillStyle = paper
  fit(first.value, 250, w - fx - 48, display)
  ctx.fillText(first.value, fx, field.h - 108)
  font(38, 500)
  ctx.fillText(first.label, fx, field.h - 48)
  rest.forEach((f, i) => {
    const y = 560 + i * 90
    ctx.fillStyle = ink
    display(60)
    ctx.fillText(f.value, x, y)
    ctx.fillStyle = token('--muted-foreground')
    font(34)
    ctx.fillText(f.label, x + 210, y)
  })

  if (d.bars.length) {
    ctx.fillStyle = token('--muted-foreground')
    fit(d.barsTitle, 30, inner, font)
    ctx.fillText(d.barsTitle, x, 890)
    d.bars.forEach((b, i) => {
      const y = 970 + i * 70
      ctx.fillStyle = ink
      fit(b.label, 34, 300, font)
      ctx.fillText(b.label, x, y)
      ctx.fillStyle = token('--accent')
      ctx.fillRect(x + 320, y - 25, inner - 420, 26)
      ctx.fillStyle = token('--field')
      ctx.fillRect(x + 320, y - 25, (inner - 420) * (b.percentile / 100), 26)
      ctx.fillStyle = ink
      font(38, 600)
      ctx.textAlign = 'right'
      ctx.fillText(String(b.percentile), x + inner, y)
      ctx.textAlign = 'left'
    })
  }
  ctx.fillStyle = token('--muted-foreground')
  fit(d.footer, 28, inner - 280, font)
  ctx.fillText(d.footer, x, h - 60)
  ctx.textAlign = 'right'
  ctx.fillStyle = ink
  display(30)
  ctx.fillText('PL-Dashboard', x + inner, h - 60)
  ctx.textAlign = 'left'
}
