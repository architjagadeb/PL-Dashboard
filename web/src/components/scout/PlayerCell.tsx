import { Link } from 'react-router'
import type { PlayerSummary } from '@/api/types'
import { Flag } from '@/components/scout/Flag'
import { INACTIVE_LABEL, POSITION_LABEL } from '@/lib/labels'
import { cn } from '@/lib/utils'

/** Name (linking to the profile) over club and position; inactive players carry a flag. */
export function PlayerCell({ player, link = true, className }: {
  player: PlayerSummary
  link?: boolean
  className?: string
}) {
  return (
    <div className={cn('min-w-0', className)}>
      <div className="flex min-w-0 items-center gap-2">
        {link ? (
          <Link
            to={`/players/${encodeURIComponent(player.player_id)}`}
            className="truncate rounded-sm font-medium text-foreground underline-offset-4 hover:underline"
          >
            {player.display_name}
          </Link>
        ) : (
          <span className="truncate font-medium">{player.display_name}</span>
        )}
        {player.lifecycle_status === 'inactive' && <Flag>{INACTIVE_LABEL}</Flag>}
      </div>
      <p className="truncate text-sm text-muted-foreground">
        <abbr title={player.club.name} className="no-underline">{player.club.short_name}</abbr>
        {', '}
        {POSITION_LABEL[player.position]}
      </p>
    </div>
  )
}
