import { createPersistedStore, isId, isRecord, safeStorage } from '@/state/persisted'

/**
 * The shortlist stays in this browser (BR-10, NFR-34): only player IDs and when they were saved,
 * never sent to the API except to look the players up. Versioned so a later format can migrate.
 */
export interface ShortlistEntry {
  player_id: string
  added_at: string
}

interface Stored {
  version: 1
  entries: ShortlistEntry[]
}

const EMPTY: Stored = { version: 1, entries: [] }

function validate(raw: unknown): Stored | null {
  if (!isRecord(raw) || raw.version !== 1 || !Array.isArray(raw.entries)) return null
  const seen = new Set<string>()
  const entries: ShortlistEntry[] = []
  for (const e of raw.entries) {
    // Skip malformed or duplicate entries rather than discarding the whole list (AC-091, AC-086).
    if (!isRecord(e) || !isId(e.player_id) || seen.has(e.player_id)) continue
    seen.add(e.player_id)
    entries.push({ player_id: e.player_id, added_at: typeof e.added_at === 'string' ? e.added_at : '' })
  }
  return { version: 1, entries }
}

const store = createPersistedStore<Stored>({
  key: 'pl-dashboard.shortlist',
  storage: () => safeStorage('localStorage'),
  fallback: EMPTY,
  validate,
})

export const shortlist = {
  entries: () => store.get().entries,
  has: (id: string) => store.get().entries.some((e) => e.player_id === id),
  /** Adds once; saving a player already on the list changes nothing (AC-086). */
  add(id: string, now = new Date()) {
    if (!isId(id) || shortlist.has(id)) return
    store.set({ version: 1, entries: [...store.get().entries, { player_id: id, added_at: now.toISOString() }] })
  },
  /** Removing a player who is not on the list is a no-op (AC-088). */
  remove(id: string) {
    const entries = store.get().entries
    if (!entries.some((e) => e.player_id === id)) return
    store.set({ version: 1, entries: entries.filter((e) => e.player_id !== id) })
  },
  /** Puts an entry back where it was (undo after removal). */
  restore(entry: ShortlistEntry, index: number) {
    if (shortlist.has(entry.player_id)) return
    const entries = [...store.get().entries]
    entries.splice(Math.max(0, Math.min(index, entries.length)), 0, entry)
    store.set({ version: 1, entries })
  },
  reset: store.reset,
}

export function useShortlist(): ShortlistEntry[] {
  return store.use().entries
}
