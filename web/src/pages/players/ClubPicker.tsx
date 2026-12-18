import { useMemo, useState } from 'react'
import { Popover } from 'radix-ui'
import { ChevronDown } from 'lucide-react'
import type { Club } from '@/api/types'
import { Button } from '@/components/ui/button'
import { cn } from '@/lib/utils'

/** Searchable multi-select of the season's clubs, from /reference. */
export function ClubPicker({ clubs, selected, onChange, disabled, unavailable }: {
  clubs: Club[]
  selected: string[]
  onChange: (ids: string[]) => void
  disabled?: boolean
  unavailable?: boolean
}) {
  const [filter, setFilter] = useState('')
  const shown = useMemo(() => {
    const f = filter.trim().toLocaleLowerCase()
    return f ? clubs.filter((c) => `${c.name} ${c.short_name}`.toLocaleLowerCase().includes(f)) : clubs
  }, [clubs, filter])

  const toggle = (id: string) => onChange(selected.includes(id) ? selected.filter((x) => x !== id) : [...selected, id])

  return (
    <Popover.Root onOpenChange={(open) => !open && setFilter('')}>
      <Popover.Trigger asChild>
        <Button variant={selected.length ? 'secondary' : 'outline'} disabled={disabled}>
          {selected.length ? `Clubs, ${selected.length} chosen` : 'Clubs'}
          <ChevronDown aria-hidden />
        </Button>
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content
          align="start"
          sideOffset={6}
          className="z-50 w-72 rounded-sm border bg-popover p-2 text-popover-foreground motion-safe:data-[state=open]:animate-in motion-safe:data-[state=open]:fade-in motion-safe:data-[state=closed]:animate-out motion-safe:data-[state=closed]:fade-out"
        >
          {unavailable ? (
            <p className="p-2 text-sm text-ink-2">Clubs could not be loaded from the local API.</p>
          ) : (
            <>
              <label className="block">
                <span className="sr-only">Filter clubs</span>
                <input
                  type="search"
                  autoComplete="off"
                  value={filter}
                  onChange={(e) => setFilter(e.target.value)}
                  placeholder="Filter clubs"
                  className="h-9 w-full rounded-sm border border-input bg-background px-3 text-sm placeholder:text-muted-foreground focus-visible:outline-2 focus-visible:-outline-offset-1 focus-visible:outline-ring"
                />
              </label>
              <fieldset className="mt-2 max-h-72 overflow-y-auto">
                <legend className="sr-only">Clubs</legend>
                {shown.length === 0 && <p className="p-2 text-sm text-muted-foreground">No clubs match.</p>}
                {shown.map((club) => (
                  <label
                    key={club.club_id}
                    className={cn(
                      'flex h-9 cursor-pointer items-center gap-2.5 rounded-sm px-2 text-sm hover:bg-muted',
                      selected.includes(club.club_id) && 'text-foreground',
                    )}
                  >
                    <input
                      type="checkbox"
                      checked={selected.includes(club.club_id)}
                      onChange={() => toggle(club.club_id)}
                      className="size-4 accent-primary"
                    />
                    <span className="flex-1">{club.name}</span>
                    <span className="text-muted-foreground">{club.short_name}</span>
                  </label>
                ))}
              </fieldset>
              {selected.length > 0 && (
                <div className="mt-2 border-t pt-2">
                  <Button variant="ghost" size="sm" onClick={() => onChange([])}>Clear clubs</Button>
                </div>
              )}
            </>
          )}
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  )
}
