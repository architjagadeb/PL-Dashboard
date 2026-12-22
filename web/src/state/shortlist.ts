import { createPersistedStore, isId, isRecord, safeStorage } from '@/state/persisted'

/**
 * The shortlist: only player IDs and when they were saved. Without accounts it stays in this browser.
 * For a signed-in user it belongs to the account and this is a copy (ADR-0006, state/shortlist-sync.ts).
 * It is never sent to our API except to look the players up. Versioned so a later format can migrate.
 */
export interface ShortlistEntry {
  player_id: string
  added_at: string
}

interface Stored {
  version: 1
  entries: ShortlistEntry[]
  /** The account this is a copy of; absent for players saved without one. */
  owner?: string
}

/** Hears about each change the user makes, after it is on screen. */
export interface ShortlistListener {
  added: (entry: ShortlistEntry) => void
  removed: (entry: ShortlistEntry, index: number) => void
}
let listener: ShortlistListener | null = null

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
  return { version: 1, entries, ...(isId(raw.owner) && { owner: raw.owner }) }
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
    const entry = { player_id: id, added_at: now.toISOString() }
    store.set({ ...store.get(), entries: [...store.get().entries, entry] })
    listener?.added(entry)
  },
  /** Removing a player who is not on the list is a no-op (AC-088). */
  remove(id: string) {
    const entries = store.get().entries
    const index = entries.findIndex((e) => e.player_id === id)
    if (index < 0) return
    store.set({ ...store.get(), entries: entries.filter((e) => e.player_id !== id) })
    listener?.removed(entries[index], index)
  },
  /** Puts an entry back where it was (undo after removal). */
  restore(entry: ShortlistEntry, index: number) {
    if (shortlist.has(entry.player_id)) return
    const entries = [...store.get().entries]
    entries.splice(Math.max(0, Math.min(index, entries.length)), 0, entry)
    store.set({ ...store.get(), entries })
    listener?.added(entry)
  },
  owner: () => store.get().owner,
  /** Replaces the whole list with an account's, or with nothing. Listeners are not told. */
  replace: (entries: ShortlistEntry[], owner?: string) => store.set({ version: 1, entries, ...(owner && { owner }) }),
  listen: (next: ShortlistListener | null) => { listener = next },
  reset: store.reset,
}

export function useShortlist(): ShortlistEntry[] {
  return store.use().entries
}
