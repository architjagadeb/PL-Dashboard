import { useRef } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router'
import { useNext } from '@/api/hooks'
import type { NextItem, NextResponse, PlayerSummary } from '@/api/types'
import { Overprint } from '@/components/scout/Overprint'
import { Segments } from '@/components/scout/Segments'
import { StatValueText } from '@/components/scout/StatValueText'
import { EmptyState, ErrorState, LoadingRows } from '@/components/scout/states'
import { Button } from '@/components/ui/button'
import { ordinal } from '@/lib/fan'
import { formatNumber } from '@/lib/format'
import { POSITION_LABEL, POSITION_PLURAL } from '@/lib/labels'
import { useSwap } from '@/lib/motion'
import { listWords } from '@/lib/summary'
import { useDocumentTitle } from '@/lib/title'
import { AGES, nextHref, readNext } from '@/pages/next/params'
import { StarNames, StarSearch } from '@/pages/next/StarPicks'
import { cn } from '@/lib/utils'
import { compareHref } from '@/state/compare'

/**
 * "Who's the next …?": the young players whose numbers are closest to a star's. It says "nobody yet"
 * when no young player is in the closest quarter, however good a headline the nearest one would make.
 */
export function Next() {
  const [params] = useSearchParams()
  const navigate = useNavigate()
  const { star, age } = readNext(params)
  const next = useNext(star, age)
  const name = next.data?.star.display_name
  useDocumentTitle(name ? `The next ${name}` : 'Who’s next')

  const head = useRef<HTMLHeadingElement>(null)
  const card = useRef<HTMLDivElement>(null)
  useSwap(head, next.data?.star.player_id)
  useSwap(card, next.data?.star.player_id)

  return (
    <Overprint
      headRef={head}
      className="-mt-10 pt-10 min-[60rem]:min-h-[calc(100svh-4rem)]"
      lines={['Who’s the next', `${star ? (name ?? '…') : 'star'}?`]}
      max={10}
      sideFirst
      main={(
        <div className="space-y-8 min-[60rem]:pb-16">
          <p className="max-w-prose text-lg text-ink-2">
            Pick a star, and see which young players put up the most similar numbers this season.
          </p>
          {star && (
            <>
              <Segments
                label="Age"
                value={String(age)}
                onChange={(a) => navigate(nextHref(star, AGES.find((x) => String(x) === a)), { replace: true })}
                options={AGES.map((a) => ({ value: String(a), label: `${a} or under` }))}
              />
              {next.isPending ? (
                <LoadingRows label="Looking for the next one" rows={5} columns={3} />
              ) : next.isError ? (
                <ErrorState error={next.error} onRetry={() => next.refetch()} />
              ) : (
                <Answer data={next.data} />
              )}
            </>
          )}
        </div>
      )}
      side={(
        <div className="space-y-8 min-[60rem]:sticky min-[60rem]:top-24">
          {next.data && star && <div ref={card}><StarFacts player={next.data.star} /></div>}
          <div>
            <StarNames skip={star || undefined} quiet={Boolean(star)} />
            <div className="mt-4"><StarSearch skip={star || undefined} /></div>
          </div>
        </div>
      )}
    />
  )
}

function StarFacts({ player }: { player: PlayerSummary }) {
  return (
    <p className="text-lg">
      <Link to={`/players/${encodeURIComponent(player.player_id)}`} className="font-heading text-title font-bold underline decoration-2 underline-offset-6">{player.display_name}</Link>
      <span className="mt-3 block" />
      {player.club.name}, {POSITION_LABEL[player.position].toLowerCase()}
      <br />
      <StatValueText stat={player.minutes} /> minutes this season
    </p>
  )
}

function Answer({ data }: { data: NextResponse }) {
  const { star, items } = data
  const name = star.display_name
  const group = POSITION_PLURAL[star.position]
  if (data.status === 'abstained') {
    return <EmptyState figure="sieve" title={`${name} cannot be compared yet`}>{data.reason}.</EmptyState>
  }
  if (items.length === 0) {
    return (
      <EmptyState figure="sieve" title="Nobody yet">
        No {data.age_max}-or-under {group} younger than {name} have played {data.min_minutes}+ minutes.
      </EmptyState>
    )
  }
  const close = items.filter((i) => i.close)
  const rest = items.filter((i) => !i.close)
  return (
    <div className="space-y-10">
      <section aria-labelledby="answer-title">
        <h2 id="answer-title" className="text-title">
          {close.length ? `Closest to ${name}` : 'Nobody yet'}
        </h2>
        {close.length ? (
          <ol className="mt-3 divide-y">
            {close.map((i) => <Match key={i.player.player_id} item={i} data={data} />)}
          </ol>
        ) : (
          <p className="mt-2 max-w-prose text-ink-2">
            No young player’s numbers are really close to {name}’s this season.
          </p>
        )}
      </section>
      {rest.length > 0 && (
        <section aria-labelledby="rest-title">
          <h2 id="rest-title" className="text-section">{close.length ? 'Further away' : 'The nearest young players'}</h2>
          <p className="mt-1 text-ink-2">These are not close matches. They are only the nearest at that age.</p>
          <ol className="mt-2 divide-y">
            {rest.map((i) => <Match key={i.player.player_id} item={i} data={data} />)}
          </ol>
        </section>
      )}
      <p className="max-w-prose text-sm text-muted-foreground">
        This compares per-90 numbers this season for {group} with {formatNumber(data.min_minutes)}+ minutes. It does not
        see style, role or potential, and it is not a prediction.
        {data.unknown_age > 0 && ` ${data.unknown_age} players are left out because their age is missing.`}
      </p>
    </div>
  )
}

function Match({ item, data }: { item: NextItem; data: NextResponse }) {
  const { player } = item
  return (
    <li className="flex flex-col py-6">
      <h3 className={cn('leading-none tracking-[-0.035em]', item.close ? 'text-4xl' : 'text-2xl')}>
        <Link to={`/players/${encodeURIComponent(player.player_id)}`} className="underline-offset-4 hover:underline">
          {player.display_name}
        </Link>
      </h3>
      <p className="mt-2 text-muted-foreground">
        {player.club.name}, {player.age.value} years old, {formatNumber(player.minutes.value ?? 0)} minutes
      </p>
      <p className="mt-4 font-medium">{ordinal(item.overall_rank)} closest of {data.others}, at any age</p>
      <p className="mt-1 text-ink-2">
        Most alike on {listWords(item.alike_on.map(midSentence))}. Biggest difference: {item.differs_higher ? 'more' : 'fewer'}{' '}
        {midSentence(item.differs_on)}.
      </p>
      <Button asChild variant="link" className="mt-3 self-start">
        <Link to={compareHref([data.star.player_id, player.player_id])}>Compare with {data.star.display_name}</Link>
      </Button>
    </li>
  )
}

const midSentence = (label: string) => label.toLowerCase()
