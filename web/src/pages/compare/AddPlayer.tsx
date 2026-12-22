import { useEffect, useState } from 'react'
import { Popover } from 'radix-ui'
import { Plus } from 'lucide-react'
import { usePlayers } from '@/api/hooks'
import type { PlayerSummary } from '@/api/types'
import { Button } from '@/components/ui/button'
import { POSITION_LABEL } from '@/lib/labels'

const DELAY = 250

/** A name search that picks one player, for the comparison unless `label` says otherwise. */
export function AddPlayer({ exclude, onAdd, primary = false, label = 'Add player' }: {
  exclude: string[]
  onAdd: (player: PlayerSummary) => void
  primary?: boolean
  label?: string
}) {
  const [open, setOpen] = useState(false)
  const [text, setText] = useState('')
  const [q, setQ] = useState('')

  useEffect(() => {
    const timer = setTimeout(() => setQ(text.trim()), DELAY)
    return () => clearTimeout(timer)
  }, [text])

  const results = usePlayers({ q, limit: 8 })
  const enabled = q.length > 0
  const items = enabled ? (results.data?.items ?? []).filter((p) => !exclude.includes(p.player_id)) : []

  return (
    <Popover.Root open={open} onOpenChange={(next) => { setOpen(next); if (!next) { setText(''); setQ('') } }}>
      <Popover.Trigger asChild>
        <Button variant={primary ? 'default' : 'outline'}><Plus aria-hidden />{label}</Button>
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content align="start" sideOffset={6} className="z-50 w-80 rounded-sm border bg-popover p-2 text-popover-foreground">
          <label className="block">
            <span className="sr-only">Player name</span>
            <input
              type="search"
              autoComplete="off"
              autoFocus
              maxLength={100}
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder="Player name"
              className="h-9 w-full rounded-sm border border-input bg-background px-3 text-sm placeholder:text-muted-foreground focus-visible:outline-2 focus-visible:-outline-offset-1 focus-visible:outline-ring"
            />
          </label>
          <div className="mt-2 min-h-10" aria-live="polite">
            {!enabled ? (
              <p className="p-2 text-sm text-muted-foreground">Type a name to search.</p>
            ) : results.isError ? (
              <p className="p-2 text-sm text-ink-2">Search failed: the local API could not be reached.</p>
            ) : results.isPending || results.isPlaceholderData ? (
              <p className="p-2 text-sm text-muted-foreground">Searching</p>
            ) : items.length === 0 ? (
              <p className="p-2 text-sm text-muted-foreground">No players match.</p>
            ) : (
              <ul aria-label="Matching players">
                {items.map((p) => (
                  <li key={p.player_id}>
                    <button
                      type="button"
                      onClick={() => { onAdd(p); setOpen(false); setText(''); setQ('') }}
                      className="flex w-full items-baseline justify-between gap-3 rounded-sm px-2 py-2 text-left text-sm transition-colors duration-120 hover:bg-muted motion-reduce:transition-none"
                    >
                      <span className="truncate">{p.display_name}</span>
                      <span className="shrink-0 text-muted-foreground">{p.club.short_name}, {POSITION_LABEL[p.position]}</span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  )
}
