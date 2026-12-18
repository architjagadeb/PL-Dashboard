import { type FormEvent, type KeyboardEvent, useEffect, useId, useRef, useState } from 'react'
import { useNavigate } from 'react-router'
import { ArrowRight, Search } from 'lucide-react'
import { useQuery } from '@tanstack/react-query'
import { api } from '@/api/client'
import { INACTIVE_LABEL, POSITION_LABEL } from '@/lib/labels'
import { cn } from '@/lib/utils'
import { OPEN_EVENT, type SearchTarget as Target } from '@/lib/search'

const MIN_CHARS = 2
const MAC = typeof navigator !== 'undefined' && /Mac|iPhone|iPad/.test(navigator.platform)
const SUGGESTIONS = 6

function isTyping(target: EventTarget | null) {
  return target instanceof HTMLElement && (target.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName))
}

/** `value`, settled for `ms` (so each keystroke does not query the API). */
function useSettled(value: string, ms: number) {
  const [settled, setSettled] = useState(value)
  useEffect(() => {
    const t = window.setTimeout(() => setSettled(value), ms)
    return () => window.clearTimeout(t)
  }, [value, ms])
  return settled
}

/**
 * The navbar's player search, command style: "/" or Cmd/Ctrl+K focuses it (never while typing
 * in another field); typing lists matching players under it, arrow keys move through them, Enter
 * opens the highlighted player. Enter with nothing highlighted searches the directory, as before.
 */
export function CommandSearch() {
  const navigate = useNavigate()
  const [q, setQ] = useState('')
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(-1)
  const [target, setTarget] = useState<Target>('profile')
  const inputRef = useRef<HTMLInputElement>(null)
  const boxRef = useRef<HTMLDivElement>(null)
  const listId = useId()

  const term = useSettled(q.trim(), 180)
  const enabled = open && term.length >= MIN_CHARS
  const results = useQuery({
    queryKey: ['players', { q: term, include_inactive: true, limit: SUGGESTIONS }],
    // The signal lets React Query abort a request once typing moves on to a newer term.
    queryFn: ({ signal }) => api.players({ q: term, include_inactive: true, limit: SUGGESTIONS }, signal),
    enabled,
    retry: false,
  })
  const items = enabled && results.data ? results.data.items : []
  const showPanel = open && q.trim().length >= MIN_CHARS
  const total = items.length + 1 // the players, then "all results"

  // "/" and Cmd/Ctrl+K focus the search from anywhere, unless the user is typing in a field.
  useEffect(() => {
    function onKey(event: globalThis.KeyboardEvent) {
      const slash = event.key === '/' && !event.metaKey && !event.ctrlKey && !event.altKey
      const cmdK = event.key.toLowerCase() === 'k' && (event.metaKey || event.ctrlKey) && !event.altKey
      if ((slash || cmdK) && !isTyping(event.target)) {
        event.preventDefault()
        inputRef.current?.focus()
        inputRef.current?.select()
      }
    }
    function onOpen(event: Event) {
      setTarget((event as CustomEvent<Target>).detail)
      setOpen(true)
      inputRef.current?.focus()
    }
    window.addEventListener('keydown', onKey)
    window.addEventListener(OPEN_EVENT, onOpen)
    return () => {
      window.removeEventListener('keydown', onKey)
      window.removeEventListener(OPEN_EVENT, onOpen)
    }
  }, [])

  const playerHref = (id: string) => `/players/${encodeURIComponent(id)}${target === 'similar' ? '/similar' : ''}`

  // Close when focus or a click leaves the search.
  useEffect(() => {
    if (!open) return
    function onDown(event: PointerEvent) {
      if (!boxRef.current?.contains(event.target as Node)) setOpen(false)
    }
    document.addEventListener('pointerdown', onDown)
    return () => document.removeEventListener('pointerdown', onDown)
  }, [open])

  function finish(to: string) {
    setTarget('profile')
    setOpen(false)
    setActive(-1)
    setQ('')
    inputRef.current?.blur()
    navigate(to)
  }

  function directory() {
    return q.trim() ? `/players?q=${encodeURIComponent(q.trim())}` : '/players'
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    if (showPanel && active >= 0 && active < items.length) finish(playerHref(items[active].player_id))
    else finish(directory())
  }

  function onKeyDown(event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === 'Escape') {
      if (open && showPanel) event.preventDefault()
      setOpen(false)
      setActive(-1)
    } else if (showPanel && (event.key === 'ArrowDown' || event.key === 'ArrowUp')) {
      event.preventDefault()
      // Rows are 0 to total - 1; -1 is the field itself, between the last row and the first.
      setActive((i) => {
        const next = i + (event.key === 'ArrowDown' ? 1 : -1)
        return next >= total ? -1 : next < -1 ? total - 1 : next
      })
    }
  }

  const activeIndex = active >= total ? -1 : active
  const optionId = (i: number) => `${listId}-option-${i}`

  return (
    <div ref={boxRef} className="relative w-full min-w-0">
      <form role="search" onSubmit={submit}>
        <label className="relative block">
          <span className="sr-only">Search players</span>
          <Search aria-hidden className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
          <input
            ref={inputRef}
            type="search"
            name="q"
            autoComplete="off"
            value={q}
            onChange={(e) => { setQ(e.target.value); setOpen(true); setActive(-1) }}
            onFocus={() => setOpen(true)}
            onBlur={() => { if (!q) setTarget('profile') }}
            onKeyDown={onKeyDown}
            placeholder={target === 'similar' ? 'Whose similar players?' : 'Search players'}
            role="combobox"
            aria-autocomplete="list"
            aria-expanded={showPanel}
            aria-controls={listId}
            aria-activedescendant={showPanel && activeIndex >= 0 ? optionId(activeIndex) : undefined}
            className="h-10 w-full rounded-full border border-input bg-card pl-9 pr-16 text-sm text-foreground placeholder:text-muted-foreground focus-visible:outline-2 focus-visible:-outline-offset-1 focus-visible:outline-ring pointer-coarse:h-11 max-[60rem]:pr-4 [&::-webkit-search-cancel-button]:appearance-none"
          />
          <span aria-hidden className={cn('pointer-events-none absolute right-2.5 top-1/2 flex -translate-y-1/2 gap-1 max-[60rem]:hidden', q && 'hidden')}>
            <kbd className="rounded-sm border border-input px-1.5 text-xs text-muted-foreground">/</kbd>
            <kbd className="rounded-sm border border-input px-1.5 text-xs text-muted-foreground">{MAC ? '⌘K' : 'Ctrl K'}</kbd>
          </span>
        </label>
      </form>
      {showPanel && (
        <div className="absolute inset-x-0 top-full z-50 mt-2 overflow-hidden rounded-md border bg-popover text-popover-foreground max-[60rem]:fixed max-[60rem]:inset-x-4 max-[60rem]:top-16">
          {enabled && results.isError && (
            <div role="alert" className="flex min-h-12 items-center justify-between gap-3 border-b px-4 py-2 text-sm text-muted-foreground">
              <span>Search unavailable: the local API could not be reached</span>
              <button
                type="button"
                onPointerDown={(e) => e.preventDefault()}
                onClick={() => results.refetch()}
                className="h-9 shrink-0 rounded-full border border-input px-3 text-sm text-foreground transition-colors duration-120 hover:bg-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring pointer-coarse:h-11"
              >
                Try again
              </button>
            </div>
          )}
          {enabled && results.isSuccess && items.length === 0 && (
            <p role="status" className="border-b px-4 py-3 text-sm text-muted-foreground">No players match “{term}”</p>
          )}
          <ul id={listId} role="listbox" aria-label="Matching players" className="max-h-[min(24rem,60svh)] overflow-y-auto p-1.5">
            {items.map((p, i) => (
              <li
                key={p.player_id}
                id={optionId(i)}
                role="option"
                aria-selected={activeIndex === i}
                onPointerDown={(e) => e.preventDefault()}
                onClick={() => finish(playerHref(p.player_id))}
                onPointerMove={() => setActive(i)}
                className={cn(
                  'flex min-h-12 cursor-pointer items-center justify-between gap-4 rounded-sm px-3 py-2',
                  activeIndex === i && 'bg-muted',
                )}
              >
                <span className="min-w-0">
                  <span className="block truncate text-sm font-medium text-foreground">{p.display_name}</span>
                  <span className="block truncate text-xs text-muted-foreground">
                    {p.club.name}, {POSITION_LABEL[p.position]}
                  </span>
                </span>
                {p.lifecycle_status === 'inactive' && (
                  <span className="shrink-0 rounded-full border px-2 py-0.5 text-xs text-muted-foreground">{INACTIVE_LABEL}</span>
                )}
              </li>
            ))}
            <li
              id={optionId(items.length)}
              role="option"
              aria-selected={activeIndex === items.length}
              onPointerDown={(e) => e.preventDefault()}
              onClick={() => finish(directory())}
              onPointerMove={() => setActive(items.length)}
              className={cn(
                'flex min-h-11 cursor-pointer items-center gap-2 rounded-sm px-3 text-sm text-ink-2',
                activeIndex === items.length && 'bg-muted text-foreground',
              )}
            >
              <ArrowRight aria-hidden className="size-4 text-muted-foreground" />
              All results for “{q.trim()}”
            </li>
          </ul>
        </div>
      )}
    </div>
  )
}
