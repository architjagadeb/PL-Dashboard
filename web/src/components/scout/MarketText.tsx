import type { StatValue } from '@/api/types'
import { StatValueText } from '@/components/scout/StatValueText'
import { formatPrice } from '@/lib/format'

/** A fantasy price ("£10.5m"), or the reason there is none. */
export function PriceText({ stat }: { stat: StatValue }) {
  if (stat.state !== 'recorded' || stat.value === null) return <StatValueText stat={stat} />
  return <span className="tabular-nums">{formatPrice(stat.value)}</span>
}

/** The share of fantasy managers who own the player, or the reason there is none. */
export function OwnedText({ stat }: { stat: StatValue }) {
  if (stat.state !== 'recorded' || stat.value === null) return <StatValueText stat={stat} />
  return <span className="tabular-nums">{stat.value.toFixed(1)}%</span>
}
