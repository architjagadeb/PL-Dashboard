import { useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { Trash2 } from 'lucide-react'
import { useLookup } from '@/api/hooks'
import type { PlayerSummary } from '@/api/types'
import { ExportShortlist } from '@/components/scout/ExportShortlist'
import { PlayerCell } from '@/components/scout/PlayerCell'
import { StatValueText } from '@/components/scout/StatValueText'
import { EmptyState, ErrorState, LoadingRows } from '@/components/scout/states'
import { Button } from '@/components/ui/button'
import { formatDate } from '@/lib/format'
import { useDocumentTitle } from '@/lib/title'
import { COMPARE_MAX, COMPARE_MIN, compareHref } from '@/state/compare'
import { useAccount } from '@/state/account'
import { type ShortlistEntry, shortlist, useShortlist } from '@/state/shortlist'

const UNDO_MS = 8000

interface Removed {
  entry: ShortlistEntry
  index: number
  name: string
}

export function Shortlist() {
  useDocumentTitle('Shortlist')
  const entries = useShortlist()
  const signedIn = useAccount().status === 'in'
  const ids = entries.map((e) => e.player_id)
  const lookup = useLookup(ids)
  const navigate = useNavigate()
  const [picked, setPicked] = useState<string[]>([])
  const [removed, setRemoved] = useState<Removed | null>(null)
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined)

  useEffect(() => () => clearTimeout(timer.current), [])

  const byId = new Map<string, PlayerSummary>((lookup.data?.found ?? []).map((p) => [p.player_id, p]))
  const chosen = picked.filter((id) => ids.includes(id))

  function remove(entry: ShortlistEntry, name: string) {
    const index = entries.findIndex((e) => e.player_id === entry.player_id)
    shortlist.remove(entry.player_id)
    setPicked((p) => p.filter((x) => x !== entry.player_id))
    setRemoved({ entry, index, name })
    clearTimeout(timer.current)
    timer.current = setTimeout(() => setRemoved(null), UNDO_MS)
  }

  function undo() {
    if (!removed) return
    shortlist.restore(removed.entry, removed.index)
    setRemoved(null)
    clearTimeout(timer.current)
  }

  const toggle = (id: string) => setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p, id]))
  const canCompare = chosen.length >= COMPARE_MIN && chosen.length <= COMPARE_MAX

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-title">Shortlist</h1>
          <p className="mt-2 text-ink-2">
            {entries.length === 1 ? '1 saved player' : `${entries.length} saved players`}, {signedIn ? 'saved to your account' : 'kept in this browser only'}.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
        {entries.length > 0 && <ExportShortlist ids={ids.filter((id) => byId.has(id))} />}
        {entries.length >= COMPARE_MIN && (
          <div className="flex items-center gap-3">
            <p className="text-sm text-muted-foreground" aria-live="polite">
              {chosen.length > COMPARE_MAX ? `Choose at most ${COMPARE_MAX} to compare` : `${chosen.length} chosen to compare`}
            </p>
            <Button
              variant={canCompare ? 'default' : 'secondary'}
              disabled={!canCompare}
              onClick={() => navigate(compareHref(chosen))}
            >
              Compare chosen
            </Button>
          </div>
        )}
        </div>
      </header>

      <div aria-live="polite" className="min-h-0">
        {removed && (
          <p className="flex items-center gap-3 border-y py-2 text-sm text-ink-2">
            Removed {removed.name} from the shortlist.
            <Button variant="link" size="sm" onClick={undo}>Undo</Button>
          </p>
        )}
      </div>

      {entries.length === 0 ? (
        <EmptyState
          figure="drawer"
          title="No players saved yet"
          action={<Button asChild><Link to="/players">Browse players</Link></Button>}
        >
          Add players from the list, a profile or a similar-players list to keep them here.
        </EmptyState>
      ) : lookup.isPending ? (
        <LoadingRows label="Loading saved players" rows={Math.min(entries.length, 8)} columns={5} />
      ) : lookup.isError ? (
        <ErrorState error={lookup.error} onRetry={() => lookup.refetch()} />
      ) : (
        <div className="relative overflow-x-auto">
          <table className="w-full min-w-[46rem] border-collapse text-left">
            <caption className="sr-only">Saved players, in the order they were saved</caption>
            <thead>
              <tr className="border-b text-sm text-muted-foreground">
                <th scope="col" className="sticky left-0 z-10 bg-background py-2 pr-6 font-normal">
                  <span className="pl-8">Player</span>
                </th>
                <th scope="col" className="w-20 py-2 pr-6 text-right font-normal">Age</th>
                <th scope="col" className="w-28 py-2 pr-6 text-right font-normal">Minutes</th>
                <th scope="col" className="w-36 py-2 pr-6 font-normal">Saved</th>
                <th scope="col" className="w-32 py-2 font-normal"><span className="sr-only">Actions</span></th>
              </tr>
            </thead>
            <tbody>
              {entries.map((entry) => {
                const player = byId.get(entry.player_id)
                const name = player?.display_name ?? `Player ${entry.player_id}`
                return (
                  <tr key={entry.player_id} className="border-b">
                    <td className="sticky left-0 z-10 max-w-0 bg-background py-2.5 pr-6 max-[60rem]:max-w-56 max-[60rem]:min-w-48">
                      <div className="flex items-start gap-4">
                        <span className="flex h-6 w-4 shrink-0 items-center">
                          {player && (
                            <input
                              type="checkbox"
                              aria-label={`Choose ${name} to compare`}
                              checked={chosen.includes(entry.player_id)}
                              onChange={() => toggle(entry.player_id)}
                              className="size-4 accent-mark"
                            />
                          )}
                        </span>
                        {player ? (
                          <PlayerCell player={player} className="flex-1" />
                        ) : (
                          <div className="min-w-0">
                            <p className="font-medium">Not in the current data</p>
                            <p className="text-sm text-muted-foreground">Saved player ID {entry.player_id} no longer matches a player.</p>
                          </div>
                        )}
                      </div>
                    </td>
                    <td className="py-2.5 pr-6 text-right">{player && <StatValueText stat={player.age} />}</td>
                    <td className="py-2.5 pr-6 text-right">{player && <StatValueText stat={player.minutes} />}</td>
                    <td className="py-2.5 pr-6 text-sm text-muted-foreground">{entry.added_at ? formatDate(entry.added_at) : 'Unknown'}</td>
                    <td className="py-2.5 text-right">
                      <Button variant="ghost" size="sm" aria-label={`Remove ${name} from the shortlist`} onClick={() => remove(entry, name)}>
                        <Trash2 aria-hidden />Remove
                      </Button>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
