import type { DirectoryResponse, PlayerSummary, ReferenceResponse } from '@/api/types'
import { makePlayer } from '@/test/fixtures/players'

// A fake local API over synthetic players, filtering like backend/api/directory.py. Test-only.
export const META = { dataset_version: '1', data_as_of: '2026-08-29T06:00:12Z', latest_final_gameweek: 2, metric_definitions_version: 'x' }

export const CLUBS = [
  { club_id: '1', name: 'Alpha Town', short_name: 'ALP' },
  { club_id: '2', name: 'Beta United', short_name: 'BET' },
]

export const REFERENCE: ReferenceResponse = {
  meta: META,
  clubs: CLUBS,
  positions: [{ code: 'GKP', label: 'Goalkeeper' }, { code: 'DEF', label: 'Defender' }, { code: 'MID', label: 'Midfielder' }, { code: 'FWD', label: 'Forward' }],
}

export function makeSquad(n: number): PlayerSummary[] {
  const positions = ['GKP', 'DEF', 'MID', 'FWD'] as const
  return Array.from({ length: n }, (_, i) => makePlayer({
    player_id: String(i + 1),
    display_name: `Player ${String(i + 1).padStart(3, '0')}`,
    club: CLUBS[i % 2],
    position: positions[i % 4],
    minutes: i === 2 ? { value: null, state: 'missing' } : { value: 90 * i, state: 'recorded' },
    lifecycle_status: i % 10 === 9 ? 'inactive' : 'active',
  }))
}

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })

export function fakeApi(players: PlayerSummary[]) {
  const calls: URL[] = []
  const fetch = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
    const url = new URL(String(input), 'http://localhost')
    calls.push(url)
    if (url.pathname === '/api/v1/reference') return json(REFERENCE)
    if (url.pathname === '/api/v1/players') {
      const q = url.searchParams.get('q')?.toLowerCase() ?? ''
      const pos = url.searchParams.getAll('position')
      const clubs = url.searchParams.getAll('club')
      const inactive = url.searchParams.get('include_inactive') === 'true'
      const limit = Number(url.searchParams.get('limit') ?? 50)
      const offset = Number(url.searchParams.get('offset') ?? 0)
      const hits = players.filter((p) =>
        (!q || p.display_name.toLowerCase().includes(q))
        && (inactive || q || p.lifecycle_status === 'active')
        && (!pos.length || pos.includes(p.position))
        && (!clubs.length || clubs.includes(p.club.club_id)))
      const items = hits.slice(offset, offset + limit)
      const body: DirectoryResponse = {
        meta: META, total: hits.length, excluded_missing_count: 0, items,
        empty_reason: items.length ? null : hits.length
          ? { code: 'offset_beyond_results', message: `There are ${hits.length} matching players; the offset is past the end.` }
          : { code: 'no_players_match', message: 'No players match the search and filters.' },
      }
      return json(body)
    }
    return json({ type: 'about:blank', title: 'Not found', status: 404, detail: 'Not found', code: 'not_found' }, 404)
  })
  return { fetch, calls, playerCalls: () => calls.filter((u) => u.pathname === '/api/v1/players') }
}
