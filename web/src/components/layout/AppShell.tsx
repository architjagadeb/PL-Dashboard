import { type FormEvent, useEffect, useRef, useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router'
import { Popover } from 'radix-ui'
import { Menu, Search } from 'lucide-react'
import { DataLine } from '@/components/layout/DataLine'
import { CompareTray } from '@/components/scout/CompareTray'
import { Button } from '@/components/ui/button'
import { useShortlist } from '@/state/shortlist'
import { cn } from '@/lib/utils'

const NAV = [
  { to: '/players', label: 'Players' },
  { to: '/compare', label: 'Compare' },
  { to: '/shortlist', label: 'Shortlist' },
]

function isTyping(target: EventTarget | null) {
  return target instanceof HTMLElement && (target.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName))
}

export function AppShell() {
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const saved = useShortlist().length
  const [q, setQ] = useState('')
  const searchRef = useRef<HTMLInputElement>(null)

  // A new page (not a filter or tab change) starts at the top, with focus on the main region so screen
  // readers announce it. Profile tabs count as the same page.
  const page = pathname.replace(/\/similar$/, '')
  const firstPage = useRef(page)
  useEffect(() => {
    if (page === firstPage.current) return
    firstPage.current = page
    window.scrollTo(0, 0)
    document.getElementById('main')?.focus({ preventScroll: true })
  }, [page])

  // "/" focuses the search field from anywhere, unless the user is already typing.
  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      if (event.key === '/' && !event.metaKey && !event.ctrlKey && !event.altKey && !isTyping(event.target)) {
        event.preventDefault()
        searchRef.current?.focus()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  function submit(event: FormEvent) {
    event.preventDefault()
    navigate(q.trim() ? `/players?q=${encodeURIComponent(q.trim())}` : '/players')
  }

  return (
    <div className="flex min-h-svh flex-col">
      <a
        href="#main"
        className="sr-only z-50 rounded-sm bg-primary px-3 py-2 text-sm text-primary-foreground focus:not-sr-only focus:fixed focus:left-4 focus:top-3"
      >
        Skip to content
      </a>
      <header className="sticky top-0 z-40 border-b bg-background">
        <div className="mx-auto flex h-14 max-w-7xl items-center gap-8 px-8 max-[60rem]:gap-3 max-[60rem]:px-6">
          <Link to="/" aria-label="PL-Dashboard home" className="rounded-sm text-base font-semibold">
            PL-Dashboard
          </Link>
          <nav aria-label="Main" className="max-[60rem]:hidden">
            <ul className="flex items-center gap-1">
              {NAV.map((item) => (
                <li key={item.to}>
                  <NavLink
                    to={item.to}
                    aria-label={item.to === '/shortlist' && saved > 0 ? `${item.label}, ${saved} saved` : undefined}
                    className={({ isActive }) =>
                      cn(
                        'block rounded-sm px-3 py-1.5 text-sm transition-colors duration-120 ease-out motion-reduce:transition-none',
                        isActive ? 'bg-muted text-foreground' : 'text-muted-foreground hover:text-foreground',
                      )}
                  >
                    {item.label}
                    {item.to === '/shortlist' && saved > 0 && (
                      <span aria-hidden className="ml-1.5 tabular-nums text-muted-foreground">{saved}</span>
                    )}
                  </NavLink>
                </li>
              ))}
            </ul>
          </nav>
          <NarrowMenu saved={saved} />
          <form role="search" onSubmit={submit} className="ml-auto w-full max-w-xs min-w-0">
            <label className="relative block">
              <span className="sr-only">Search players</span>
              <Search aria-hidden className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
              <input
                ref={searchRef}
                type="search"
                name="q"
                autoComplete="off"
                value={q}
                onChange={(e) => setQ(e.target.value)}
                placeholder="Search players"
                className="h-9 w-full rounded-sm border border-input bg-card pl-9 pr-9 text-sm text-foreground placeholder:text-muted-foreground focus-visible:outline-2 focus-visible:-outline-offset-1 focus-visible:outline-ring"
              />
              <kbd
                aria-hidden
                className="pointer-events-none max-[60rem]:hidden absolute right-2 top-1/2 -translate-y-1/2 rounded-sm border border-input px-1.5 text-xs text-muted-foreground"
              >
                /
              </kbd>
            </label>
          </form>
        </div>
      </header>
      <div className="mx-auto w-full max-w-7xl px-8 pt-3 max-[60rem]:px-6">
        <DataLine />
      </div>
      <main id="main" tabIndex={-1} className="mx-auto w-full max-w-7xl flex-1 px-8 py-8 outline-none max-[60rem]:px-6">
        <Outlet />
      </main>
      {!pathname.startsWith('/compare') && <CompareTray />}
      <footer className="border-t">
        <p className="mx-auto max-w-7xl px-8 py-4 text-sm text-muted-foreground max-[60rem]:px-6">
          Private, local use only. Statistics show resemblance in data, not tactical role or quality.
        </p>
      </footer>
    </div>
  )
}

/** Under 60rem the three section links move into a menu. */
function NarrowMenu({ saved }: { saved: number }) {
  const [open, setOpen] = useState(false)
  return (
    <Popover.Root open={open} onOpenChange={setOpen}>
      <Popover.Trigger asChild>
        <Button variant="ghost" size="sm" className="min-[60rem]:hidden">
          <Menu aria-hidden />Menu
        </Button>
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content align="start" sideOffset={6} className="z-50 w-56 rounded-sm border bg-popover p-1 text-popover-foreground">
          <nav aria-label="Main">
            <ul>
              {NAV.map((item) => (
                <li key={item.to}>
                  <NavLink
                    to={item.to}
                    onClick={() => setOpen(false)}
                    className={({ isActive }) => cn(
                      'flex h-10 items-center justify-between rounded-sm px-3 text-sm',
                      isActive ? 'bg-muted text-foreground' : 'text-ink-2 hover:bg-muted hover:text-foreground',
                    )}
                  >
                    {item.label}
                    {item.to === '/shortlist' && saved > 0 && <span className="tabular-nums text-muted-foreground">{saved}</span>}
                  </NavLink>
                </li>
              ))}
            </ul>
          </nav>
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  )
}
