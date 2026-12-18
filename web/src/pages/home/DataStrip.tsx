import { useRef } from 'react'
import { usePlayers, useReference } from '@/api/hooks'
import { formatDate } from '@/lib/format'
import { useCountUp } from '@/lib/motion'
import { CONTAINER } from '@/pages/home/layout'

const CELL = 'flex flex-col-reverse justify-end gap-3 bg-background px-6 py-8 max-[60rem]:px-4 max-[60rem]:py-6'
const whole = (n: number) => Math.round(n).toLocaleString('en-GB')

// The directory's default query (players currently listed), one row: only its total is used.
const TOTAL_QUERY = { limit: 1 }

/**
 * Neutral facts about the data, every one given by the API: players listed (the directory's
 * total), clubs, the latest final gameweek (reference endpoint) and when it was updated. Nothing
 * is counted in the browser, and a fact the API does not give is left out.
 */
export function DataStrip() {
  const { data } = useReference()
  const players = usePlayers(TOTAL_QUERY)
  if (!data) return null
  const gw = data.meta.latest_final_gameweek
  const total = players.data?.total
  const facts = 2 + (total != null ? 1 : 0) + (gw != null ? 1 : 0)
  return (
    <section aria-label="The data" className={CONTAINER}>
      <dl className={`grid ${facts === 4 ? 'grid-cols-4' : facts === 3 ? 'grid-cols-3' : 'grid-cols-2'} gap-px overflow-hidden rounded-lg border bg-border max-[60rem]:grid-cols-2`}>
        {total != null && <Fact label="Players listed" value={total} />}
        <Fact label="Clubs" value={data.clubs.length} />
        {gw != null && <Fact label="Latest gameweek" value={gw} />}
        <div data-stagger className={CELL}>
          <dt className="text-sm text-muted-foreground">Updated</dt>
          <dd className="text-[clamp(1.5rem,0.9rem+1.6vw,2.25rem)] leading-[1.15] font-medium whitespace-nowrap tabular-nums">{formatDate(data.meta.data_as_of)}</dd>
        </div>
      </dl>
    </section>
  )
}

function Fact({ label, value }: { label: string; value: number }) {
  const ref = useRef<HTMLElement>(null)
  useCountUp(ref, value, whole)
  return (
    <div data-stagger className={CELL}>
      <dt className="text-sm text-muted-foreground">{label}</dt>
      <dd ref={ref} className="text-[clamp(2.5rem,1.5rem+3vw,4rem)] leading-none font-medium tabular-nums">{whole(value)}</dd>
    </div>
  )
}
