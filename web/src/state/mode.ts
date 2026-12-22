import { createPersistedStore, isRecord, safeStorage } from '@/state/persisted'

/**
 * Fan or scout: one app, two sets of cards and filters. Every address works in both modes; the mode
 * only decides what is on the page. A first visit is in fan mode (owner decision, 2026-12-22).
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

export const useMode = (): Mode => store.use().mode
