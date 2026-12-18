import { type FormEvent, useState } from 'react'
import { NavLink, Outlet, useNavigate } from 'react-router'
import { Search } from 'lucide-react'
import { cn } from '@/lib/utils'

const NAV = [
  { to: '/players', label: 'Players' },
  { to: '/compare', label: 'Compare' },
  { to: '/shortlist', label: 'Shortlist' },
]

export function AppShell() {
  const navigate = useNavigate()
  const [q, setQ] = useState('')

  function submit(event: FormEvent) {
    event.preventDefault()
    navigate(q.trim() ? `/players?q=${encodeURIComponent(q.trim())}` : '/players')
  }

  return (
    <div className="flex min-h-svh flex-col bg-background text-foreground">
      <header className="sticky top-0 z-20 border-b bg-background/95 backdrop-blur">
        <div className="mx-auto flex h-14 max-w-7xl items-center gap-6 px-6">
          <NavLink to="/" className="font-heading text-sm font-semibold tracking-tight">
            PL-Dashboard
          </NavLink>
          <nav aria-label="Main" className="flex items-center gap-1 text-sm">
            {NAV.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  cn('rounded-md px-3 py-1.5 text-muted-foreground transition-colors hover:text-foreground',
                    isActive && 'bg-muted font-medium text-foreground')}
              >
                {item.label}
              </NavLink>
            ))}
          </nav>
          <form role="search" onSubmit={submit} className="ml-auto w-full max-w-xs">
            <label className="relative block">
              <span className="sr-only">Search players</span>
              <Search aria-hidden className="pointer-events-none absolute left-2.5 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
              <input
                value={q}
                onChange={(e) => setQ(e.target.value)}
                placeholder="Search players"
                className="h-9 w-full rounded-md border bg-background pl-8 pr-3 text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring"
              />
            </label>
          </form>
        </div>
      </header>
      <main className="mx-auto w-full max-w-7xl flex-1 px-6 py-8">
        <Outlet />
      </main>
      <footer className="border-t">
        <p className="mx-auto max-w-7xl px-6 py-4 text-xs text-muted-foreground">
          Private, local use only. Statistics show resemblance in data, not tactical role or quality.
        </p>
      </footer>
    </div>
  )
}
