import { useSyncExternalStore } from 'react'
import { account } from '@/state/account'
import { type ShortlistEntry, shortlist } from '@/state/shortlist'

/**
 * Keeps the shortlist in the signed-in user's account. The page changes at once and the account is
 * written after, one change at a time; a change the account refuses is undone and said so.
 */
const TABLE = 'shortlist_entries'
export const SHORTLIST_MAX = 500 // the database's own limit (supabase/migrations)

let problem: string | null = null
const listeners = new Set<() => void>()
function setProblem(next: string | null) {
  problem = next
  listeners.forEach((l) => l())
}
export const useShortlistProblem = () => useSyncExternalStore(
  (l) => { listeners.add(l); return () => void listeners.delete(l) }, () => problem)
export const dismissShortlistProblem = () => setProblem(null)

const row = (e: ShortlistEntry) => {
  const time = new Date(e.added_at)
  return { player_id: e.player_id, added_at: (Number.isNaN(time.getTime()) ? new Date() : time).toISOString() }
}

const remote = {
  async list(): Promise<ShortlistEntry[]> {
    const { data, error } = await (await account.supabase()).from(TABLE).select('player_id, added_at').order('added_at')
    if (error) throw error
    return data.map(row)
  },
  async add(entries: ShortlistEntry[]) {
    const { error } = await (await account.supabase()).from(TABLE)
      .upsert(entries.map(row), { onConflict: 'user_id,player_id', ignoreDuplicates: true })
    if (error) throw error
  },
  async remove(id: string) {
    const { error } = await (await account.supabase()).from(TABLE).delete().eq('player_id', id)
    if (error) throw error
  },
}

const isFull = (error: unknown) => String((error as { message?: string })?.message).includes('shortlist_full')

/** One signed-in user's list, from sign-in to sign-out. Returns the function that ends it. */
function open(owner: string): () => void {
  let active = true
  let queue: Promise<void> = Promise.resolve()
  const waiting: (() => void)[] = [] // changes made while the account's list is still loading
  let loaded = false

  // Players saved here before there was an account join it. A copy of an account's list does not: the
  // account may have changed on another device. Someone else's copy is dropped.
  const before = shortlist.owner() === undefined ? shortlist.entries() : []
  if (shortlist.owner() !== undefined && shortlist.owner() !== owner) shortlist.replace([], owner)

  const run = (job: () => Promise<void>, undo: () => void, failed: string) => {
    queue = queue.then(async () => {
      if (!active) return
      try {
        await job()
      } catch (error) {
        if (!active) return
        quietly(undo)
        setProblem(isFull(error) ? `A shortlist holds up to ${SHORTLIST_MAX} players.` : failed)
      }
    })
  }

  const changes = {
    added(entry: ShortlistEntry) {
      if (!loaded) waiting.push(() => { if (!shortlist.has(entry.player_id)) shortlist.restore(entry, Infinity) })
      run(() => remote.add([entry]), () => shortlist.remove(entry.player_id), 'That player could not be saved to your account. Try again.')
    },
    removed(entry: ShortlistEntry, index: number) {
      if (!loaded) waiting.push(() => shortlist.remove(entry.player_id))
      run(() => remote.remove(entry.player_id), () => shortlist.restore(entry, index), 'That player could not be removed from your account. Try again.')
    },
  }
  /** Changes the list on screen without writing it to the account again. */
  function quietly(change: () => void) {
    shortlist.listen(null)
    change()
    if (active) shortlist.listen(changes)
  }

  shortlist.listen(changes)
  run(async () => {
    let entries = await remote.list()
    const known = new Set(entries.map((e) => e.player_id))
    const extra = before.filter((e) => !known.has(e.player_id)).slice(0, Math.max(0, SHORTLIST_MAX - entries.length))
    if (extra.length > 0) {
      await remote.add(extra)
      entries = [...entries, ...extra.map(row)].sort((a, b) => a.added_at.localeCompare(b.added_at))
    }
    if (!active) return
    quietly(() => {
      shortlist.replace(entries, owner)
      waiting.forEach((change) => change())
    })
    loaded = true
  }, () => { loaded = true }, 'Your saved shortlist could not be loaded. Reload the page to try again.')

  return () => {
    active = false
    shortlist.listen(null)
    setProblem(null)
  }
}

let close: (() => void) | null = null
let current: string | null = null

function follow() {
  const a = account.get()
  if (a.status === 'loading' || a.status === 'off') return
  const id = a.status === 'in' ? a.id : null
  if (id === current && (id || shortlist.owner() === undefined)) return
  close?.()
  close = null
  current = id
  if (id) close = open(id)
  else if (shortlist.owner() !== undefined) shortlist.replace([]) // signed out: leave no copy behind
}

/** Follows the account from now on. Returns the function that stops it. */
export function startShortlistSync(): () => void {
  const stop = account.subscribe(follow)
  follow()
  return () => {
    stop()
    close?.()
    close = null
    current = null
  }
}
