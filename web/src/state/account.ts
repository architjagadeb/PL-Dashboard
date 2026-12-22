import { useSyncExternalStore } from 'react'
import { accountsOn } from '@/lib/accounts'
import type { Supabase } from '@/lib/supabase'
import { safeStorage } from '@/state/persisted'

/**
 * Who is signed in. `off`: this build has no accounts and everything is open. `loading`: a session is
 * stored or a sign-in has just come back, and is being checked.
 */
export type Account =
  | { status: 'off' | 'loading' | 'out' }
  | { status: 'in'; id: string; email: string }

const STORED = 'pl-dashboard.account' // SESSION_KEY in lib/supabase.ts, which this must not load
const NEXT = 'pl-dashboard.sign-in-next'

let state: Account | undefined
let client: Promise<Supabase> | undefined
const listeners = new Set<() => void>()

function initial(): Account {
  if (!accountsOn()) return { status: 'off' }
  const returning = new URLSearchParams(window.location.search).has('code')
  let stored = false
  try {
    stored = safeStorage('localStorage')?.getItem(STORED) != null
  } catch {
    // storage blocked: nobody is signed in
  }
  return { status: returning || stored ? 'loading' : 'out' }
}

const get = (): Account => (state ??= initial())

function set(next: Account) {
  const now = get()
  // A refreshed token is not a new account.
  if (now.status === next.status && (now.status !== 'in' || next.status !== 'in' || (now.id === next.id && now.email === next.email))) return
  state = next
  listeners.forEach((l) => l())
}

/** The Supabase client, loaded once. */
function supabase(): Promise<Supabase> {
  client ??= import('@/lib/supabase').then(({ connect }) => {
    const c = connect()
    c.auth.onAuthStateChange((_, session) => {
      set(session ? { status: 'in', id: session.user.id, email: session.user.email ?? '' } : { status: 'out' })
    })
    return c
  }).catch((error) => {
    client = undefined // so the next attempt can try again
    set({ status: 'out' })
    throw error
  })
  return client
}

function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => void listeners.delete(listener)
}

export const account = {
  get,
  subscribe,
  supabase,
  /** Checks a stored session or finishes a sign-in. Does nothing for a visitor who has neither. */
  start() {
    if (get().status === 'loading') void supabase().catch(() => {})
  },
  /** For the three locked requests; null when accounts are off or nobody is signed in. */
  async token(): Promise<string | null> {
    if (get().status === 'off' || get().status === 'out') return null
    const { data } = await (await supabase()).auth.getSession()
    return data.session?.access_token ?? null
  },
  /** This browser only: other devices stay signed in. */
  async signOut() {
    const { error } = await (await supabase()).auth.signOut({ scope: 'local' })
    if (error) throw error
  },
  /** Where to go after signing in; kept in this tab, because the visitor leaves the site in between. */
  rememberReturn: (next: string) => {
    try { safeStorage('sessionStorage')?.setItem(NEXT, next) } catch { /* they land on the home page */ }
  },
  returnTo: (): string | null => {
    try { return safeStorage('sessionStorage')?.getItem(NEXT) ?? null } catch { return null }
  },
  /** Tests only. */
  reset() {
    state = undefined
    client = undefined
  },
}

export const useAccount = (): Account => useSyncExternalStore(subscribe, get)

/** Scout tools show for a signed-in user, while a stored session is checked, and when accounts are off. */
export const unlocked = (a: Account) => a.status !== 'out'
