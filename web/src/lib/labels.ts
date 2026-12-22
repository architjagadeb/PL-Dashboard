import type { PlayerSummary } from '@/api/types'

export const POSITION_LABEL: Record<PlayerSummary['position'], string> = {
  GKP: 'Goalkeeper',
  DEF: 'Defender',
  MID: 'Midfielder',
  FWD: 'Forward',
}

export const POSITION_PLURAL: Record<PlayerSummary['position'], string> = {
  GKP: 'goalkeepers',
  DEF: 'defenders',
  MID: 'midfielders',
  FWD: 'forwards',
}

/** The API's inactive status means the player is no longer in the league data; it says no more than that. */
export const INACTIVE_LABEL = 'No longer listed'
