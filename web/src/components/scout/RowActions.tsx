import { Bookmark, BookmarkCheck, Check, Plus } from 'lucide-react'
import type { PlayerSummary } from '@/api/types'
import { Button } from '@/components/ui/button'
import { COMPARE_MAX, compareSelection, useCompareSelection } from '@/state/compare'
import { shortlist, useShortlist } from '@/state/shortlist'
import { cn } from '@/lib/utils'

/**
 * "Compare" and "Shortlist" toggles for one player. Each name is its visible word plus the player
 * ("Compare Abbot"), so it never changes; whether it is on is announced by aria-pressed (WCAG 2.5.3:
 * the visible word is part of the name). Compare is disabled, with the reason, once four are chosen.
 */
export function RowActions({ player, className }: { player: PlayerSummary; className?: string }) {
  const selection = useCompareSelection()
  const saved = useShortlist().some((e) => e.player_id === player.player_id)
  const chosen = selection.some((x) => x.player_id === player.player_id)
  const full = !chosen && selection.length >= COMPARE_MAX
  const name = player.display_name

  return (
    <div className={cn('flex items-center justify-end gap-1', className)}>
      <Button
        size="sm"
        variant={chosen ? 'secondary' : 'ghost'}
        aria-pressed={chosen}
        aria-label={`Compare ${name}`}
        disabled={full}
        title={full ? `Up to ${COMPARE_MAX} players can be compared` : undefined}
        onClick={() => (chosen ? compareSelection.remove(player.player_id) : compareSelection.add(player))}
      >
        {chosen ? <Check aria-hidden /> : <Plus aria-hidden />}
        Compare
      </Button>
      <Button
        size="sm"
        variant={saved ? 'secondary' : 'ghost'}
        aria-pressed={saved}
        aria-label={`Shortlist ${name}`}
        onClick={() => (saved ? shortlist.remove(player.player_id) : shortlist.add(player.player_id))}
      >
        {saved ? <BookmarkCheck aria-hidden /> : <Bookmark aria-hidden />}
        Shortlist
      </Button>
    </div>
  )
}
