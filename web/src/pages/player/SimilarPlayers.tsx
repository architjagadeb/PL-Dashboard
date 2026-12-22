import { useId, useRef, type ReactNode } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router'
import { ArrowLeftRight, ChevronDown } from 'lucide-react'
import { useSimilar, useSimilarExtended, useSimilarOptions } from '@/api/hooks'
import type { Position, SimilarOptions, SimilarResponse, SimilarResult } from '@/api/types'
import { Flag } from '@/components/scout/Flag'
import { NoticeList } from '@/components/scout/Notice'
import { RowActions } from '@/components/scout/RowActions'
import { StatValueText } from '@/components/scout/StatValueText'
import { EmptyState, ErrorState, LoadingRows } from '@/components/scout/states'
import { Button } from '@/components/ui/button'
import { Switch } from '@/components/ui/switch'
import { formatNumber } from '@/lib/format'
import { INACTIVE_LABEL, POSITION_LABEL } from '@/lib/labels'
import { useSlideOpen, useStagger } from '@/lib/motion'
import { cn } from '@/lib/utils'
import { compareHref, compareSelection } from '@/state/compare'
import { useProfile } from '@/pages/player/context'

const LIMIT_MAX = 50
const LIMIT_STEP = 10
const GROUP: Record<Position, string> = { GKP: 'goalkeepers', DEF: 'defenders', MID: 'midfielders', FWD: 'forwards' }

const sentence = (text: string) => (text ? text[0].toUpperCase() + text.slice(1) : text)

/**
 * The match ledger: the frozen V1 similarity list for one player, with its limits in the same frame.
 * `?fewer=1` asks for the same method on a larger pool instead (PROPOSAL_FEWER_MINUTES_TOGGLE); the
 * choice lives only in the URL, so the tab always opens on the validated list.
 */
export function SimilarPlayers() {
  const profile = useProfile()
  const id = profile.player.player_id
  const [params, setParams] = useSearchParams()
  const limitParam = Number.parseInt(params.get('limit') ?? '', 10)
  const limit = Number.isFinite(limitParam) && limitParam >= 1 ? Math.min(limitParam, LIMIT_MAX) : undefined
  const open = params.get('open')
  const options = useSimilarOptions()
  const wanted = params.get('fewer') === '1'
  const fewer = wanted && options.data?.available !== false
  const standard = useSimilar(id, limit, !fewer)
  const extended = useSimilarExtended(id, limit, fewer)
  const similar = fewer ? extended : standard

  const labels = Object.fromEntries(profile.season_stats.map((s) => [s.metric_id, s.label]))

  function setParam(key: string, value: string | null) {
    const next = new URLSearchParams(params)
    if (value === null) next.delete(key)
    else next.set(key, value)
    setParams(next, { replace: true, preventScrollReset: true })
  }

  function setFewer(on: boolean) {
    const next = new URLSearchParams(params)
    next.delete('open') // the open row may not be in the other list
    if (on) next.set('fewer', '1')
    else next.delete('fewer')
    setParams(next, { replace: true, preventScrollReset: true })
  }

  // Above the frame and always mounted, so it keeps keyboard focus while the other list loads.
  return (
    <div className="space-y-6">
      {(options.data ? options.data.available : wanted) && (
        <FewerMinutes on={fewer} onChange={setFewer} description={options.data?.description} />
      )}
      {results()}
    </div>
  )

  function results() {
    if (similar.isPending) {
      return <div className="ledger-frame bg-card px-5"><LoadingRows label="Finding similar players" rows={6} columns={4} /></div>
    }
    if (similar.isError) return <ErrorState error={similar.error} onRetry={() => similar.refetch()} />

    const data = similar.data
    return (
      <>
        <section aria-labelledby="ledger-title" className="ledger-frame bg-card">
          <LedgerHeader data={data} labels={labels} />
          {data.status === 'abstained' ? (
            <Abstained data={data} options={fewer ? undefined : options.data} />
          ) : (
            <Ledger
              data={data}
              open={open}
              onToggle={(pid) => setParam('open', open === pid ? null : pid)}
            />
          )}
        </section>
        {data.status === 'ok' && data.results.length > 0 && data.results.length < LIMIT_MAX
          && (limit === undefined || data.results.length >= limit) && (
          <Button
            variant="outline"
            onClick={() => setParam('limit', String(Math.min(LIMIT_MAX, data.results.length + LIMIT_STEP)))}
          >
            Show more
          </Button>
        )}
        <NoticeList notices={data.notices} label="About these results" />
      </>
    )
  }
}

function FewerMinutes({ on, onChange, description }: { on: boolean; onChange: (on: boolean) => void; description?: string }) {
  const id = useId()
  return (
    <div className="flex items-start gap-3">
      <Switch id={id} checked={on} onCheckedChange={onChange} aria-describedby={description ? `${id}-help` : undefined} />
      <div className="min-w-0 pt-1.5 pointer-coarse:pt-2.5">
        <label htmlFor={id} className="cursor-pointer">Include players with fewer minutes</label>
        {description && <p id={`${id}-help`} className="mt-0.5 max-w-prose text-sm text-muted-foreground">{description}</p>}
      </div>
    </div>
  )
}

function LedgerHeader({ data, labels }: { data: SimilarResponse; labels: Record<string, string> }) {
  const pool = data.pool
  const group = pool ? GROUP[pool.position as Position] ?? pool.position : null
  const features = pool?.features.map((f) => labels[f] ?? f) ?? []
  return (
    <header className="space-y-3 border-b p-5">
      <div className="flex flex-wrap items-center gap-3">
        <h2 id="ledger-title" className="text-section font-semibold">Similar players</h2>
        {/experimental/i.test(data.configuration_status) ? (
          <Flag title={`${data.configuration_status} (${data.meta.similarity_configuration_version})`}>Experimental configuration</Flag>
        ) : data.configuration_status ? (
          <Flag>{data.configuration_status}</Flag>
        ) : null}
        {data.confidence.category && (
          <Flag>{data.confidence.category === 'low' ? 'Low confidence' : 'Normal confidence'}</Flag>
        )}
      </div>
      {pool && data.status === 'ok' && (
        <p className="text-ink-2">
          Compared with <span className="tabular-nums">{formatNumber(pool.eligible_candidates ?? 0)}</span> other {group}{' '}
          with at least <span className="tabular-nums">{formatNumber(pool.min_minutes)}</span> minutes, on per-90 values
          of <span className="tabular-nums">{features.length}</span> statistics.
        </p>
      )}
      {data.confidence.reasons.length > 0 && (
        <div>
          <p className="text-sm text-muted-foreground">Why confidence is low:</p>
          <ul className="mt-1 list-disc space-y-0.5 pl-5 text-sm text-ink-2">
            {data.confidence.reasons.map((r) => <li key={r}>{sentence(r)}.</li>)}
          </ul>
        </div>
      )}
      {features.length > 0 && (
        <details className="group text-sm">
          <summary className="cursor-pointer rounded-sm text-muted-foreground hover:text-foreground">
            Statistics compared
          </summary>
          <p className="mt-1 text-ink-2">{features.join(', ')}.</p>
        </details>
      )}
    </header>
  )
}

/** `options` is given only on the default list, where the switch might still find a list for this player. */
function Abstained({ data, options }: { data: SimilarResponse; options?: SimilarOptions }) {
  const navigate = useNavigate()
  const player = data.query_player
  const switchHelps = data.abstention_reason?.code === 'insufficient_reference_minutes' && options?.available
    && (player.minutes.value ?? 0) >= options.opt_in_min_minutes
  return (
    <EmptyState
      as="h3"
      figure="sieve"
      title={`No similar players are listed for ${player.display_name}`}
      className="rounded-none border-0 bg-transparent"
      action={
        <>
          <Button asChild variant="outline">
            <Link to={`/players/${encodeURIComponent(player.player_id)}`}>View season statistics</Link>
          </Button>
          <Button
            onClick={() => {
              compareSelection.add(player)
              navigate(`/players?position=${player.position}`)
            }}
          >
            Compare manually
          </Button>
        </>
      }
    >
      {data.abstention_reason && <p>{sentence(data.abstention_reason.message)}.</p>}
      {switchHelps && (
        <p>
          Turn on “Include players with fewer minutes” above to see a low-confidence list.
        </p>
      )}
    </EmptyState>
  )
}

const COLUMNS = 'grid grid-cols-[4rem_minmax(0,1fr)_7rem_minmax(12rem,16rem)_2.75rem] gap-x-4 max-[60rem]:grid-cols-[2.5rem_minmax(0,1fr)_2.75rem] max-[60rem]:gap-x-3'

function Ledger({ data, open, onToggle }: { data: SimilarResponse; open: string | null; onToggle: (id: string) => void }) {
  const listRef = useRef<HTMLOListElement>(null)
  useStagger(listRef, ':scope > li', data.query_player.player_id)
  if (data.results.length === 0) {
    return <p className="p-5 text-ink-2">The similarity search returned no players.</p>
  }
  const max = Math.max(...data.results.map((r) => r.score), Number.EPSILON)
  return (
    <div>
      <div aria-hidden className={cn(COLUMNS, 'border-b px-5 py-2.5 text-sm text-muted-foreground max-[60rem]:hidden')}>
        <span>Rank</span>
        <span>Player</span>
        <span className="text-right">Minutes</span>
        <span>Distance, lower is closer</span>
        <span />
      </div>
      <ol ref={listRef} aria-label={`Players most similar to ${data.query_player.display_name}, closest first`}>
        {data.results.map((r) => (
          <LedgerRow key={r.player.player_id} result={r} max={max} query={data.query_player.display_name}
            queryId={data.query_player.player_id} open={open === r.player.player_id} onToggle={() => onToggle(r.player.player_id)} />
        ))}
      </ol>
    </div>
  )
}

function LedgerRow({ result, max, query, queryId, open, onToggle }: {
  result: SimilarResult
  max: number
  query: string
  queryId: string
  open: boolean
  onToggle: () => void
}) {
  const panel = useId()
  const { player } = result
  return (
    <li className={cn('border-b border-l-2 last:border-b-0', open ? 'border-l-primary bg-background/40' : 'border-l-transparent')}>
      <div className={cn(COLUMNS, 'items-center px-5 py-5 max-[60rem]:gap-y-2 max-[60rem]:px-4 max-[60rem]:py-4')}>
        <span className="self-start text-3xl leading-none font-medium tabular-nums text-muted-foreground max-[60rem]:row-span-3 max-[60rem]:text-2xl">
          <span className="sr-only">Rank </span>{result.rank}
        </span>
        <div className="min-w-0">
          <Link
            to={`/players/${encodeURIComponent(player.player_id)}`}
            className="block truncate rounded-sm text-lg font-medium text-foreground underline-offset-4 hover:underline"
          >
            {player.display_name}
          </Link>
          {/* Plain spans, not a list: the ledger's rows are the only list items here. */}
          <p className="mt-2 flex flex-wrap gap-1.5">
            <Chip>{player.club.name}</Chip>
            <Chip>{POSITION_LABEL[player.position]}</Chip>
            {player.lifecycle_status === 'inactive' && <Chip outline>{INACTIVE_LABEL}</Chip>}
            {result.below_validated_minutes && <Chip outline>Under validated minutes</Chip>}
          </p>
        </div>
        <span className="text-right tabular-nums max-[60rem]:col-start-2 max-[60rem]:row-start-2 max-[60rem]:text-left max-[60rem]:text-sm max-[60rem]:text-muted-foreground">
          <StatValueText stat={player.minutes} />{' '}
          <span className="sr-only max-[60rem]:not-sr-only">minutes</span>
        </span>
        <div className="flex items-center gap-3 max-[60rem]:col-start-2 max-[60rem]:row-start-3">
          <span className="w-12 text-right text-lg tabular-nums max-[60rem]:w-auto max-[60rem]:text-base">
            <span className="sr-only">Distance </span>{formatNumber(result.score, 2)}
          </span>
          <span aria-hidden className="h-3 flex-1 overflow-hidden rounded-full bg-muted">
            <span className="block h-full rounded-full bg-bar" style={{ width: `${(result.score / max) * 100}%` }} />
          </span>
        </div>
        <Button
          variant="ghost"
          size="icon"
          className="max-[60rem]:col-start-3 max-[60rem]:row-start-1"
          aria-expanded={open}
          aria-controls={panel}
          aria-label={`${open ? 'Hide' : 'Show'} why ${player.display_name} is listed`}
          onClick={onToggle}
        >
          <ChevronDown aria-hidden className={cn('transition-transform duration-220 ease-out motion-reduce:transition-none', open && 'rotate-180')} />
        </Button>
      </div>
      {open && <RowPanel id={panel} result={result} query={query} queryId={queryId} />}
    </li>
  )
}

/** Why a player is listed: matching and differing statistics as chips, the distance's parts, and the actions. */
function RowPanel({ id, result, query, queryId }: { id: string; result: SimilarResult; query: string; queryId: string }) {
  const ref = useRef<HTMLDivElement>(null)
  useSlideOpen(ref)
  const { player } = result
  return (
    <div ref={ref} id={id} className="space-y-6 px-5 pb-6 pl-[6.25rem] max-[60rem]:px-4">
      <div className="grid gap-6 md:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
        <Reasons title="Matches on" items={result.explanation.matches_on} empty="No single statistic is within one standard deviation." />
        <Reasons title="Differs on" items={result.explanation.differs_on} empty="No notable differences." outline />
      </div>
      <div data-reveal><Contributions result={result} query={query} /></div>
      <div data-reveal className="flex flex-wrap items-center gap-2">
        <Button asChild>
          <Link to={compareHref([queryId, player.player_id])}><ArrowLeftRight aria-hidden />Compare with {query}</Link>
        </Button>
        <RowActions player={player} className="justify-start" />
      </div>
    </div>
  )
}

/** A quiet word chip: filled for facts, outlined for flags and differences. Never coloured. */
function Chip({ children, outline = false }: { children: ReactNode; outline?: boolean }) {
  return (
    <span className={cn(
      'inline-flex min-h-6 items-center rounded-md px-2 py-0.5 text-xs leading-4 text-ink-2',
      outline ? 'border border-input' : 'bg-muted',
    )}
    >
      {children}<span className="sr-only">, </span>
    </span>
  )
}

function Reasons({ title, items, empty, outline = false }: { title: string; items: string[]; empty: string; outline?: boolean }) {
  return (
    <div data-reveal>
      <h3 className="text-sm text-muted-foreground">{title}</h3>
      {items.length ? (
        <ul className="mt-2 flex flex-wrap gap-2">
          {items.map((t) => (
            <li key={t}>
              <span className={cn('inline-flex rounded-lg px-3 py-1.5 text-sm text-ink-2', outline ? 'border border-input' : 'bg-muted')}>{t}</span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-2 text-sm text-ink-2">{empty}</p>
      )}
    </div>
  )
}

function Contributions({ result, query }: { result: SimilarResult; query: string }) {
  return (
    // Focusable so keyboard users can scroll it on narrow screens; it holds no links or buttons.
    <div tabIndex={0} role="region" aria-label="Where the distance comes from" className="relative overflow-x-auto rounded-sm">
    <table className="w-full max-w-3xl min-w-[34rem] border-collapse text-left text-sm">
      <caption className="mb-2 text-left text-muted-foreground">
        Where the distance comes from: each statistic&apos;s share of the difference, with both players&apos; per-90 values
      </caption>
      <thead>
        <tr className="border-b text-muted-foreground">
          <th scope="col" className="py-1.5 pr-4 font-normal">Statistic</th>
          <th scope="col" className="w-24 py-1.5 pr-4 text-right font-normal">{query}</th>
          <th scope="col" className="w-24 py-1.5 pr-4 text-right font-normal">{result.player.display_name}</th>
          <th scope="col" className="w-56 py-1.5 font-normal">Share of the difference</th>
        </tr>
      </thead>
      <tbody>
        {result.contributions.map((c) => (
          <tr key={c.metric_id} className="border-b last:border-b-0">
            <th scope="row" className="py-1.5 pr-4 font-normal text-ink-2">{c.label}</th>
            <td className="py-1.5 pr-4 text-right"><StatValueText stat={c.query_value} decimals={2} /></td>
            <td className="py-1.5 pr-4 text-right"><StatValueText stat={c.candidate_value} decimals={2} /></td>
            <td className="py-1.5">
              <div className="flex items-center gap-3">
                <span className="w-10 text-right tabular-nums">{formatNumber(Math.round(c.contribution * 100))}%</span>
                <span aria-hidden className="h-2 flex-1 rounded-sm bg-muted">
                  <span className="block h-full rounded-sm bg-bar" style={{ width: `${Math.min(1, Math.max(0, c.contribution)) * 100}%` }} />
                </span>
              </div>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
    </div>
  )
}
