import { useLocation, useNavigate } from 'react-router'
import { signInHref } from '@/lib/accounts'
import { account, unlocked, useAccount } from '@/state/account'
import { createPersistedStore, isRecord, safeStorage } from '@/state/persisted'

/**
 * Fan or scout: one app, two sets of cards and filters. Every address works in both modes; the mode
 * only decides what is on the page. A first visit is in fan mode (owner decision, 2026-12-22).
 * Where the site has accounts, scout mode needs one (ADR-0006): until then the page is in fan mode, and
 * the choice is kept for after signing in.
 */
export type Mode = 'fan' | 'scout'

const store = createPersistedStore<{ version: 1; mode: Mode }>({
  key: 'pl-dashboard.mode',
  storage: () => safeStorage('localStorage'),
  fallback: { version: 1, mode: 'fan' },
  validate: (raw) => (isRecord(raw) && raw.version === 1 && (raw.mode === 'fan' || raw.mode === 'scout')
    ? { version: 1, mode: raw.mode } : null),
})

export const mode = {
  get: () => store.get().mode,
  set: (next: Mode) => store.set({ version: 1, mode: next }),
  reset: store.reset,
}

export function useMode(): Mode {
  const chosen = store.use().mode
  return unlocked(useAccount()) ? chosen : 'fan'
}

/** Switches mode; a signed-out visitor who picks scout is asked to sign in, then returned to this page. */
export function useChooseMode(): (next: Mode) => void {
  const navigate = useNavigate()
  const { pathname, search } = useLocation()
  return (next) => {
    mode.set(next)
    if (next === 'scout' && !unlocked(account.get())) navigate(signInHref(pathname + search))
  }
}
