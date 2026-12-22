import { useNavigate } from 'react-router'
import { X } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { COMPARE_MAX, COMPARE_MIN, compareHref, compareSelection, useCompareSelection } from '@/state/compare'

/**
 * Docked to the bottom while 1 to 4 players are chosen: their names as removable chips and the one
 * primary action. Enters by sliding up (transform only); instant under reduced motion.
 */
export function CompareTray() {
  const items = useCompareSelection()
  const navigate = useNavigate()
  if (items.length === 0) return null
  const ready = items.length >= COMPARE_MIN

  return (
    <aside
      aria-label="Players chosen for comparison"
      className="sticky bottom-0 z-30 border-t-2 border-foreground bg-background motion-safe:animate-in motion-safe:slide-in-from-bottom-4 motion-safe:fade-in motion-safe:duration-220"
    >
      <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-3 px-8 py-3 max-[60rem]:px-6 max-[60rem]:py-2">
        <p className="text-sm text-muted-foreground">
          Compare <span className="tabular-nums">{items.length}</span> of {COMPARE_MAX}
        </p>
        <ul className="flex flex-wrap gap-2 max-[60rem]:hidden">
          {items.map((item) => (
            <li key={item.player_id} className="flex h-8 items-center gap-1 bg-muted pl-3 pr-1 text-sm">
              {item.display_name}
              <button
                type="button"
                aria-label={`Remove ${item.display_name} from comparison`}
                onClick={() => compareSelection.remove(item.player_id)}
                className="relative grid size-6 place-items-center text-muted-foreground transition-colors duration-120 hover:bg-accent hover:text-foreground motion-reduce:transition-none after:absolute after:-inset-2 after:content-['']"
              >
                <X aria-hidden className="size-3.5" />
              </button>
            </li>
          ))}
        </ul>
        <div className="ml-auto flex items-center gap-2">
          <Button variant="ghost" size="sm" onClick={() => compareSelection.clear()}>
            Clear
          </Button>
          <Button
            disabled={!ready}
            title={ready ? undefined : `Choose at least ${COMPARE_MIN} players`}
            onClick={() => navigate(compareHref(items.map((x) => x.player_id)))}
          >
            Compare
          </Button>
        </div>
        {!ready && <p className="basis-full text-sm text-muted-foreground">Choose one more player to compare.</p>}
      </div>
    </aside>
  )
}
