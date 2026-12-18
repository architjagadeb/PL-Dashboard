import { useSyncExternalStore } from 'react'

/**
 * A small external store kept in Web Storage. Reads are validated: anything stored that does not parse
 * or fails `validate` is treated as the fallback, never thrown (AC-091). Writes that fail (quota,
 * private mode) keep the in-memory value so the session still works.
 */
export function createPersistedStore<T>(options: {
  key: string
  storage: () => Storage | undefined
  fallback: T
  validate: (raw: unknown) => T | null
}) {
  const { key, storage, fallback, validate } = options
  const listeners = new Set<() => void>()
  let cache: T | undefined

  function read(): T {
    try {
      const text = storage()?.getItem(key)
      if (text == null) return fallback
      return validate(JSON.parse(text)) ?? fallback
    } catch {
      return fallback
    }
  }

  function get(): T {
    if (cache === undefined) cache = read()
    return cache
  }

  function set(next: T) {
    cache = next
    try {
      storage()?.setItem(key, JSON.stringify(next))
    } catch {
      // storage unavailable or full: keep the in-memory value
    }
    listeners.forEach((l) => l())
  }

  function subscribe(listener: () => void) {
    listeners.add(listener)
    // Another tab changed the same storage key.
    const onStorage = (event: StorageEvent) => {
      if (event.key === key || event.key === null) {
        cache = undefined
        listener()
      }
    }
    window.addEventListener('storage', onStorage)
    return () => {
      listeners.delete(listener)
      window.removeEventListener('storage', onStorage)
    }
  }

  function use(): T {
    return useSyncExternalStore(subscribe, get, () => fallback)
  }

  /** Tests only: forget the cached value so the next read comes from storage. */
  function reset() {
    cache = undefined
  }

  return { get, set, use, reset }
}

export function safeStorage(kind: 'localStorage' | 'sessionStorage'): Storage | undefined {
  try {
    return typeof window === 'undefined' ? undefined : window[kind]
  } catch {
    return undefined
  }
}

export const isRecord = (x: unknown): x is Record<string, unknown> => typeof x === 'object' && x !== null && !Array.isArray(x)
export const isId = (x: unknown): x is string => typeof x === 'string' && x.length > 0 && x.length <= 64
