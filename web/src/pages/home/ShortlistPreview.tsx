import { Link } from 'react-router'
import { useLookup } from '@/api/hooks'
import { Flag } from '@/components/scout/Flag'
import { EmptyState, ErrorState, LoadingCards } from '@/components/scout/states'
import { Button } from '@/components/ui/button'
import { INACTIVE_LABEL, POSITION_LABEL } from '@/lib/labels'
import { useShortlist } from '@/state/shortlist'

const PREVIEW = 5

/** The most recently saved players as cards, or how to save one (AC-129). */
export function ShortlistPreview() {
  const entries = useShortlist()
  const recent = entries.slice(-PREVIEW).reverse()
  const lookup = useLookup(recent.map((e) => e.player_id))
  const found = recent
    .map((e) => lookup.data?.found.find((p) => p.player_id === e.player_id))
    .filter((p) => p !== undefined)

  return (
    <section aria-labelledby="shortlist-preview">
      <div data-stagger className="flex items-baseline justify-between gap-4">
        <h2 id="shortlist-preview" className="text-title font-medium">Shortlist</h2>
        {entries.length > 0 && (
          <Link
            to="/shortlist"
            className="flex h-11 items-center rounded-sm text-sm text-ink-2 underline-offset-4 hover:text-foreground hover:underline"
          >
            All {entries.length} saved
          </Link>
        )}
      </div>
      {entries.length === 0 ? (
        <div data-stagger className="mt-10">
          <EmptyState
            as="h3"
            figure="drawer"
            title="No players saved yet"
            action={<Button asChild><Link to="/players">Browse players</Link></Button>}
          >
            Add players from the list or a profile to keep them here.
          </EmptyState>
        </div>
      ) : lookup.isError ? (
        <ErrorState as="h3" className="mt-10" error={lookup.error} onRetry={() => lookup.refetch()} />
      ) : lookup.isPending ? (
        <LoadingCards
          count={recent.length}
          label="Loading saved players"
          className="mt-10 grid grid-cols-5 gap-4 max-[75rem]:grid-cols-3 max-[60rem]:grid-cols-2 max-[30rem]:grid-cols-1"
        />
      ) : (
        <>
          <ul className="mt-10 grid grid-cols-5 gap-4 max-[75rem]:grid-cols-3 max-[60rem]:grid-cols-2 max-[30rem]:grid-cols-1">
            {found.map((p) => (
              <li
                key={p.player_id}
                data-stagger
                className="relative flex min-h-32 flex-col justify-between gap-4 rounded-lg border bg-card p-5 transition-colors duration-120 hover:border-input hover:bg-muted motion-reduce:transition-none"
              >
                <Link
                  to={`/players/${encodeURIComponent(p.player_id)}`}
                  className="text-section font-semibold text-foreground after:absolute after:inset-0 after:rounded-lg after:content-[''] focus-visible:outline-none focus-visible:after:outline-2 focus-visible:after:outline-offset-2 focus-visible:after:outline-ring"
                >
                  {p.display_name}
                </Link>
                <div className="space-y-2">
                  <p className="text-sm text-muted-foreground">{p.club.name}, {POSITION_LABEL[p.position]}</p>
                  {p.lifecycle_status === 'inactive' && <Flag>{INACTIVE_LABEL}</Flag>}
                </div>
              </li>
            ))}
          </ul>
          {found.length < recent.length && (
            <p className="mt-4 text-sm text-muted-foreground">
              {recent.length - found.length} saved{' '}
              {recent.length - found.length === 1 ? 'player is' : 'players are'} no longer in the data.
            </p>
          )}
        </>
      )}
    </section>
  )
}
