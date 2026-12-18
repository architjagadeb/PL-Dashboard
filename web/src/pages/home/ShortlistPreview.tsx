import { Link } from 'react-router'
import { useLookup } from '@/api/hooks'
import { PlayerCell } from '@/components/scout/PlayerCell'
import { useShortlist } from '@/state/shortlist'

const PREVIEW = 5

/** The most recently saved players, or how to save one (AC-129). */
export function ShortlistPreview() {
  const entries = useShortlist()
  const recent = entries.slice(-PREVIEW).reverse()
  const lookup = useLookup(recent.map((e) => e.player_id))
  const found = recent
    .map((e) => lookup.data?.found.find((p) => p.player_id === e.player_id))
    .filter((p) => p !== undefined)

  return (
    <section aria-labelledby="shortlist-preview" className="max-w-xl border-t pt-6">
      <div className="flex items-baseline justify-between gap-4">
        <h2 id="shortlist-preview" className="text-section font-semibold">Shortlist</h2>
        {entries.length > 0 && (
          <Link
            to="/shortlist"
            className="rounded-sm text-sm text-muted-foreground underline-offset-4 hover:text-foreground hover:underline"
          >
            All {entries.length} saved
          </Link>
        )}
      </div>
      {entries.length === 0 ? (
        <p className="mt-2 text-ink-2">No players saved yet. Use Shortlist on any player to keep them here.</p>
      ) : lookup.isError ? (
        <p className="mt-2 text-ink-2">Saved players could not be loaded from the local API.</p>
      ) : lookup.isPending ? (
        <p className="mt-2 text-muted-foreground">Loading saved players</p>
      ) : (
        <ul className="mt-3 divide-y border-y">
          {found.map((p) => (
            <li key={p.player_id} className="py-2.5"><PlayerCell player={p} /></li>
          ))}
          {found.length < recent.length && (
            <li className="py-2.5 text-sm text-muted-foreground">
              {recent.length - found.length} saved{' '}
              {recent.length - found.length === 1 ? 'player is' : 'players are'} no longer in the data.
            </li>
          )}
        </ul>
      )}
    </section>
  )
}
