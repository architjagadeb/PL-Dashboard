import { Link, useNavigate, useSearchParams } from 'react-router'
import { useNext } from '@/api/hooks'
import type { NextItem, NextResponse } from '@/api/types'
import { Segments } from '@/components/scout/Segments'
import { EmptyState, ErrorState, LoadingRows } from '@/components/scout/states'
import { Button } from '@/components/ui/button'
import { ordinal } from '@/lib/fan'
import { formatNumber } from '@/lib/format'
import { POSITION_PLURAL } from '@/lib/labels'
import { listWords } from '@/lib/summary'
import { useDocumentTitle } from '@/lib/title'
import { AGES, nextHref, readNext } from '@/pages/next/params'
import { StarPicks } from '@/pages/next/StarPicks'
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

  return (
    <div className="space-y-8">
      <header className="space-y-5">
        <h1 className="text-display font-medium">Who’s the next {star ? (name ?? '…') : 'star'}?</h1>
        <p className="max-w-prose text-ink-2">
          Pick a star, and see which young players put up the most similar numbers this season.
        </p>
        <StarPicks skip={star || undefined} />
      </header>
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
        <h2 id="answer-title" className="text-title font-medium">
          {close.length ? `Closest to ${name}` : 'Nobody yet'}
        </h2>
        {close.length ? (
          <ol className="mt-5 grid grid-cols-[repeat(auto-fill,minmax(19rem,1fr))] gap-4">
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
          <h2 id="rest-title" className="text-section font-semibold">{close.length ? 'Further away' : 'The nearest young players'}</h2>
          <p className="mt-1 text-ink-2">These are not close matches. They are only the nearest at that age.</p>
          <ol className="mt-4 grid grid-cols-[repeat(auto-fill,minmax(19rem,1fr))] gap-4">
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
    <li className="flex flex-col rounded-lg border bg-card p-5">
      <h3 className="text-2xl font-medium">
        <Link to={`/players/${encodeURIComponent(player.player_id)}`} className="rounded-sm underline-offset-4 hover:underline">
          {player.display_name}
        </Link>
      </h3>
      <p className="mt-1 text-muted-foreground">
        {player.club.name}, {player.age.value} years old, {formatNumber(player.minutes.value ?? 0)} minutes
      </p>
      <p className="mt-4 font-medium">{ordinal(item.overall_rank)} closest of {data.others}, at any age</p>
      <p className="mt-1 text-ink-2">
        Most alike on {listWords(item.alike_on.map(midSentence))}. Biggest difference: {item.differs_higher ? 'more' : 'fewer'}{' '}
        {midSentence(item.differs_on)}.
      </p>
      <Button asChild variant="outline" className="mt-5 self-start">
        <Link to={compareHref([data.star.player_id, player.player_id])}>Compare with {data.star.display_name}</Link>
      </Button>
    </li>
  )
}

const midSentence = (label: string) => label.toLowerCase()
