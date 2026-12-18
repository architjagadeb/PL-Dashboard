import type { PlayerSummary } from '@/api/types'
import { createPersistedStore, isId, isRecord, safeStorage } from '@/state/persisted'

/** The API compares 2 to 4 players (backend/api/comparison.py). */
export const COMPARE_MIN = 2
export const COMPARE_MAX = 4

/** What the tray needs to name a chosen player without another request. */
export interface CompareItem {
  player_id: string
  display_name: string
}

/** Players picked for comparison while browsing; this tab only (session storage). */
const store = createPersistedStore<CompareItem[]>({
  key: 'pl-dashboard.compare',
  storage: () => safeStorage('sessionStorage'),
  fallback: [],
  validate: (raw) => {
    if (!Array.isArray(raw)) return null
    const seen = new Set<string>()
    return raw
      .filter((x): x is CompareItem =>
        isRecord(x) && isId(x.player_id) && typeof x.display_name === 'string' && !seen.has(x.player_id) && !!seen.add(x.player_id))
      .slice(0, COMPARE_MAX)
  },
})

export const compareSelection = {
  items: () => store.get(),
  has: (id: string) => store.get().some((x) => x.player_id === id),
  isFull: () => store.get().length >= COMPARE_MAX,
  /** Returns false when the player is already chosen or the selection is full. */
  add(player: Pick<PlayerSummary, 'player_id' | 'display_name'>): boolean {
    if (compareSelection.has(player.player_id) || compareSelection.isFull()) return false
    store.set([...store.get(), { player_id: player.player_id, display_name: player.display_name }])
    return true
  },
  remove(id: string) {
    if (compareSelection.has(id)) store.set(store.get().filter((x) => x.player_id !== id))
  },
  /** Makes the selection exactly these players (the compare page keeps the tray in step with its URL). */
  replace(players: Pick<PlayerSummary, 'player_id' | 'display_name'>[]) {
    const next = players.slice(0, COMPARE_MAX).map((p) => ({ player_id: p.player_id, display_name: p.display_name }))
    const same = next.length === store.get().length
      && next.every((p, i) => p.player_id === store.get()[i].player_id && p.display_name === store.get()[i].display_name)
    if (!same) store.set(next)
  },
  clear() {
    if (store.get().length) store.set([])
  },
  reset: store.reset,
}

export function useCompareSelection(): CompareItem[] {
  return store.use()
}

/** The compare page URL for a set of players, in the chosen order. */
export function compareHref(ids: string[], view?: 'total'): string {
  const base = `/compare?ids=${ids.map(encodeURIComponent).join(',')}`
  return view ? `${base}&view=${view}` : base
}

/**
 * IDs from a compare URL's query string: comma-separated, each decoded on its own (so an ID containing
 * an encoded comma survives), de-duplicated, at most four.
 */
export function parseCompareIds(search: string): string[] {
  const raw = search.replace(/^\?/, '').split('&').find((part) => part.startsWith('ids='))?.slice(4)
  if (!raw) return []
  const ids = raw.replace(/\+/g, ' ').split(',').map((x) => {
    try {
      return decodeURIComponent(x).trim()
    } catch {
      return ''
    }
  }).filter(isId)
  return [...new Set(ids)].slice(0, COMPARE_MAX)
}
