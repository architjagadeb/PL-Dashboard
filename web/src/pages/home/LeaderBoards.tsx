import { Link } from 'react-router'
import { useLeaders } from '@/api/hooks'
import { ErrorState, Skeleton } from '@/components/scout/states'
import { formatRanked } from '@/lib/format'
import { cn } from '@/lib/utils'
import { CONTAINER } from '@/pages/home/layout'
import { leadersHref, leadersQuery, type LeadersState, readLeaders } from '@/pages/leaders/params'

interface Card {
  title: string
  /** What the figures are, when the title alone does not say it. */
  note?: string
  board: Partial<LeadersState> & { metric: string }
}

const SEASON: Card[] = [
  { title: 'Goals', board: { metric: 'goals_scored' } },
  { title: 'Assists', board: { metric: 'assists' } },
  { title: 'Expected goals', board: { metric: 'expected_goals' } },
  { title: 'Expected assists', board: { metric: 'expected_assists' } },
  { title: 'Tackles', board: { metric: 'tackles' } },
  { title: 'Saves', board: { metric: 'saves' } },
]
const FORM: Card[] = [
  { title: 'Goals', board: { metric: 'goals_scored', recent: true } },
  { title: 'Assists', board: { metric: 'assists', recent: true } },
  { title: 'Expected goal involvements', board: { metric: 'expected_goal_involvements', recent: true } },
]
const FINISHING: Card[] = [
  { title: 'Scoring above their xG', note: 'Goals minus expected goals. A gap this size often shrinks over a season.', board: { metric: 'goals_minus_expected' } },
  { title: 'Scoring below their xG', note: 'The chances are there; the goals have not followed yet.', board: { metric: 'goals_minus_expected', order: 'asc' } },
]
const ROWS = 5
const query = (board: Card['board']) => leadersQuery({ ...readLeaders(new URLSearchParams()), ...board }, ROWS)

/** The home page's live content. One failure stands for all of it: every card asks the same API. */
export function LeaderBoards() {
  const first = useLeaders(query(SEASON[0].board))
  if (first.isError) {
    return (
      <section aria-labelledby="leaders-title" className={CONTAINER}>
        <h2 id="leaders-title" className="text-title">Season leaders</h2>
        <ErrorState as="h3" className="mt-6" error={first.error} onRetry={() => first.refetch()} />
      </section>
    )
  }
  const to = first.data?.period.to_gameweek
  return (
    <>
      <SeasonBoards line={to ? `Totals to gameweek ${to}` : undefined} />
      <Boards id="form" title="In form" line="Totals over the last five gameweeks" cards={FORM} columns="grid-cols-[1.4fr_1fr_1fr]" />
      <Boards id="finishing" title="Finishing" cards={FINISHING} columns="grid-cols-2" />
    </>
  )
}

/** Goals lead on the blue field, running off the left of the page; the other five are set small beside it. */
function SeasonBoards({ line }: { line?: string }) {
  const [goals, ...rest] = SEASON
  return (
    <section aria-labelledby="leaders-title" className={CONTAINER}>
      <Heading id="leaders" title="Season leaders" line={line} />
      <ul className="mt-8 grid grid-cols-[minmax(0,5fr)_minmax(0,4fr)_minmax(0,4fr)] gap-x-12 gap-y-12 max-[60rem]:grid-cols-2 max-[48rem]:grid-cols-1">
        <li className="field relative row-span-3 py-10 pr-10 before:absolute before:inset-y-0 before:right-full before:w-[50vw] before:bg-field before:content-[''] max-[60rem]:col-span-full max-[60rem]:-mx-6 max-[60rem]:p-6 max-[60rem]:before:hidden">
          <LeaderCard card={goals} section="Season leaders" featured />
        </li>
        {rest.map((card, i) => (
          <li key={card.title} className={cn(i === rest.length - 1 && 'min-[60rem]:col-span-2 min-[60rem]:col-start-2')}>
            <LeaderCard card={card} section="Season leaders" />
          </li>
        ))}
      </ul>
    </section>
  )
}

function Heading({ id, title, line }: { id: string; title: string; line?: string }) {
  return (
    <div className="flex flex-wrap items-baseline gap-x-5 gap-y-1">
      <h2 id={`${id}-title`} className="text-title">{title}</h2>
      {line && <p className="text-muted-foreground">{line}</p>}
    </div>
  )
}

function Boards({ id, title, line, cards, columns }: {
  id: string
  title: string
  line?: string
  cards: Card[]
  columns: string
}) {
  return (
    <section aria-labelledby={`${id}-title`} className={CONTAINER}>
      <Heading id={id} title={title} line={line} />
      <ul className={cn('mt-8 grid gap-x-12 gap-y-12 max-[60rem]:grid-cols-2 max-[48rem]:grid-cols-1', columns)}>
        {cards.map((card) => <li key={card.title} className="min-w-0"><LeaderCard card={card} section={title} /></li>)}
      </ul>
    </section>
  )
}

/** A top five. `featured` sets the first name and figure at poster size, for the one on the field. */
function LeaderCard({ card, section, featured = false }: { card: Card; section: string; featured?: boolean }) {
  const { data, isError } = useLeaders(query(card.board))
  return (
    <article className="relative">
      <div className="flex items-baseline justify-between gap-4">
        <h3 className="text-section">{card.title}</h3>
        <Link
          to={leadersHref(card.board)}
          aria-label={`All: ${card.title}, ${section}`}
          className="relative shrink-0 text-sm text-ink-2 underline underline-offset-4 after:absolute after:-inset-3 after:content-[''] hover:text-foreground"
        >
          All
        </Link>
      </div>
      {card.note && <p className="mt-1 text-sm text-muted-foreground">{card.note}</p>}
      {isError ? (
        <p className="mt-4 text-sm text-ink-2">This list could not be loaded.</p>
      ) : !data ? (
        <div role="status" className="mt-3">
          <span className="sr-only">Loading {card.title}</span>
          {Array.from({ length: ROWS }, (_, i) => <Skeleton key={i} className={cn('my-3', i === 0 ? featured ? 'h-40' : 'h-9' : 'h-5')} />)}
        </div>
      ) : data.items.length === 0 ? (
        <p className="mt-4 text-sm text-ink-2">Nobody yet.</p>
      ) : (
        <ol className="mt-2 divide-y">
          {data.items.map((item, i) => {
            const poster = featured && i === 0
            const value = formatRanked(item.value, data.metric, data.basis)
            return (
              <li key={item.player.player_id} className={cn('flex items-baseline gap-3', poster ? 'flex-col pt-6 pb-8' : featured ? 'py-3.5 text-lg' : 'py-2')}>
                <span className={cn('shrink-0 text-sm tabular-nums text-muted-foreground', poster ? 'sr-only' : 'w-5')}>{item.place}</span>
                {poster && <span className="font-heading text-figure font-bold tabular-nums min-[60rem]:text-[clamp(10rem,17vw,15.5rem)]">{value}</span>}
                <span className={cn('min-w-0', poster ? 'mt-5 max-w-full' : 'flex-1 truncate')}>
                  <Link
                    to={`/players/${encodeURIComponent(item.player.player_id)}`}
                    className={cn('underline-offset-4 hover:underline', poster ? 'font-heading text-display font-bold'
                      : i === 0 ? 'text-xl font-semibold' : !featured && 'text-base')}
                  >
                    {item.player.display_name}
                  </Link>{' '}
                  <abbr title={item.player.club.name} className="text-sm text-muted-foreground no-underline">{item.player.club.short_name}</abbr>
                </span>
                {!poster && <span className={cn('shrink-0 tabular-nums', i === 0 ? 'text-xl font-semibold' : 'text-ink-2')}>{value}</span>}
              </li>
            )
          })}
        </ol>
      )}
    </article>
  )
}
