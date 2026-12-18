import type { PlayerSummary } from '@/api/types'

// Synthetic players for tests. Never real names, clubs or statistics (BR-11).
export function makePlayer(over: Partial<PlayerSummary> = {}): PlayerSummary {
  return {
    player_id: '1',
    display_name: 'Test Player',
    first_name: 'Test',
    last_name: 'Player',
    club: { club_id: '1', name: 'Alpha Town', short_name: 'ALP' },
    position: 'MID',
    age: { value: 24, state: 'recorded' },
    minutes: { value: 1200, state: 'recorded' },
    lifecycle_status: 'active',
    availability: null,
    ...over,
  }
}
