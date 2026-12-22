import { useEffect, useLayoutEffect, useRef, useState } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router'
import { Dialog } from 'radix-ui'
import gsap from 'gsap'
import { AlertTriangle, CircleUser, Menu, X } from 'lucide-react'
import { CommandSearch } from '@/components/layout/CommandSearch'
import { ModeSwitch } from '@/components/layout/ModeSwitch'
import { DataLine } from '@/components/layout/DataLine'
import { useReference } from '@/api/hooks'
import { formatDate } from '@/lib/format'
import { CompareTray } from '@/components/scout/CompareTray'
import { Button } from '@/components/ui/button'
import { motionAllowed } from '@/lib/motion'
import { useAccount } from '@/state/account'
import { type Mode, useMode } from '@/state/mode'
import { useShortlist } from '@/state/shortlist'
import { dismissShortlistProblem, useShortlistProblem } from '@/state/shortlist-sync'
import { accountsOn, signInHref } from '@/lib/accounts'
import { cn } from '@/lib/utils'

const NAV: { to: string; label: string; only?: Mode }[] = [
  { to: '/next', label: 'Who’s next', only: 'fan' },
  { to: '/leaders', label: 'Leaders' },
  { to: '/players', label: 'Players' },
  { to: '/compare', label: 'Compare' },
  { to: '/map', label: 'Map', only: 'scout' },
  { to: '/shortlist', label: 'Shortlist', only: 'scout' },
]

// The footer's links say a little more, so each link name on the page stays unique.
const FOOTER_NAV = [
  { to: '/next', label: 'The next star' },
  { to: '/leaders', label: 'Leaderboards' },
  { to: '/players', label: 'Player directory' },
  { to: '/compare', label: 'Compare players' },
  { to: '/map', label: 'Player map' },
  { to: '/shortlist', label: 'Your shortlist' },
]

const LEGAL_NAV = [{ to: '/privacy', label: 'Privacy' }, { to: '/terms', label: 'Terms' }]

/** The sections of the current mode. */
function useNav() {
  const current = useMode()
  return { current, items: NAV.filter((n) => !n.only || n.only === current) }
}

/** Sign in, or the account; nothing where the site has no accounts. */
function useAccountLink() {
  const { status } = useAccount()
  const { pathname, search } = useLocation()
  if (status === 'off') return null
  return status === 'out'
    ? { to: pathname === '/sign-in' ? pathname + search : signInHref(pathname + search), label: 'Sign in' }
    : { to: '/account', label: 'Account' }
}

const shortlistLabel = (saved: number) => (saved > 0 ? `Shortlist, ${saved} saved` : undefined)

/** True once the page has scrolled; the navbar's bottom rule shows only then. */
function useScrolled() {
  const [scrolled, setScrolled] = useState(false)
  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 4)
    onScroll()
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])
  return scrolled
}

export function AppShell() {
  const { pathname } = useLocation()
  const saved = useShortlist().length
  const scrolled = useScrolled()

  // A new page (not a filter or tab change) starts at the top, with focus on the main region so screen
  // readers announce it. Profile tabs count as the same page.
  const page = pathname.replace(/\/(similar|percentiles|trends|forecast)$/, '')
  const firstPage = useRef(page)
  useEffect(() => {
    if (page === firstPage.current) return
    firstPage.current = page
    window.scrollTo(0, 0)
    document.getElementById('main')?.focus({ preventScroll: true })
  }, [page])

  return (
    <div className="flex min-h-svh flex-col overflow-x-clip">
      <a
        href="#main"
        className="sr-only z-50 bg-primary px-3 py-2 text-sm text-primary-foreground focus:not-sr-only focus:fixed focus:left-4 focus:top-3"
      >
        Skip to content
      </a>
      <header
        data-scrolled={scrolled || undefined}
        className="sticky top-0 z-40 border-b border-transparent bg-background transition-colors duration-200 motion-reduce:transition-none data-scrolled:border-border"
      >
        <div className="mx-auto grid h-16 max-w-7xl grid-cols-[1fr_auto_1fr] items-center gap-6 px-8 max-[60rem]:flex max-[60rem]:gap-2 max-[60rem]:px-4">
          <div className="flex shrink-0 items-center gap-4 justify-self-start max-[60rem]:gap-2">
            <Wordmark />
            {/* One tap away on phones too; the narrowest have it in the menu only. */}
            <ModeSwitch className="max-[23rem]:hidden" />
          </div>
          <MainNav saved={saved} pathname={pathname} />
          <div className="flex min-w-0 items-center justify-end gap-3 max-[60rem]:flex-1">
            <div className="w-full max-w-72 min-w-0 max-[60rem]:max-w-none">
              <CommandSearch />
            </div>
            <DataLine className="max-[60rem]:hidden" />
            <AccountLink />
          </div>
          {/* Choosing scout while signed out moves to the sign-in page: the new key closes the menu over it. */}
          <SheetMenu key={pathname === '/sign-in' ? 'sign-in' : 'site'} saved={saved} />
        </div>
      </header>
      <main
        id="main"
        tabIndex={-1}
        className={cn(
          'w-full flex-1 outline-none',
          // The landing page lays out its own full-width sections; every other page sits in the container.
          pathname !== '/' && 'mx-auto max-w-7xl px-8 py-10 max-[60rem]:px-6',
        )}
      >
        <Outlet />
      </main>
      <ShortlistProblem />
      {!pathname.startsWith('/compare') && <CompareTray />}
      <SiteFooter />
    </div>
  )
}

function AccountLink() {
  const link = useAccountLink()
  if (!link) return null
  return (
    <Button asChild variant="ghost" size="icon" className="max-[60rem]:hidden">
      <Link to={link.to} aria-label={link.label} title={link.label}><CircleUser aria-hidden className="size-5" /></Link>
    </Button>
  )
}

/** A save the account refused, said wherever the user is. */
function ShortlistProblem() {
  const problem = useShortlistProblem()
  if (!problem) return null
  return (
    <div role="alert" className="sticky bottom-0 z-30 border-t-2 border-foreground bg-background">
      <div className="mx-auto flex max-w-7xl items-center gap-3 px-8 py-3 max-[60rem]:px-6">
        <AlertTriangle aria-hidden className="size-5 shrink-0" />
        <p className="flex-1">{problem}</p>
        <Button variant="ghost" size="sm" onClick={dismissShortlistProblem}>Close</Button>
      </div>
    </div>
  )
}

/** Data status, the sections again, and what the app is. */
function SiteFooter() {
  const { data } = useReference()
  const gw = data?.meta.latest_final_gameweek
  return (
    <footer className="bg-muted">
      <div className="mx-auto grid max-w-7xl grid-cols-[1fr_auto] gap-x-8 gap-y-4 px-8 py-10 text-sm max-[60rem]:grid-cols-1 max-[60rem]:px-6">
        <div className="space-y-1 text-muted-foreground">
          <p>An unofficial fan project, not connected to the Premier League or its clubs. Data: Fantasy Premier League.</p>
          <p>Leaderboards rank one statistic at a time, never overall quality. {accountsOn() ? 'Shortlists are saved to your account.' : 'Your shortlist stays in your browser.'}</p>
          {data && (
            <p className="tabular-nums">
              {gw ? `Gameweek ${gw} data` : 'Data'}, updated {formatDate(data.meta.data_as_of)}
            </p>
          )}
        </div>
        <nav aria-label="Footer" className="row-span-3 max-[60rem]:row-span-1 max-[60rem]:-ml-3">
          <ul className="flex flex-wrap gap-x-1">
            {[...FOOTER_NAV, ...(accountsOn() ? LEGAL_NAV : [])].map((item) => (
              <li key={item.to}>
                <Link to={item.to} className="flex h-11 items-center px-3 whitespace-nowrap text-ink-2 hover:text-foreground">
                  {item.label}
                </Link>
              </li>
            ))}
          </ul>
        </nav>
      </div>
    </footer>
  )
}

/** The app's name; a short form under 480px keeps it on one line. */
function Wordmark() {
  return (
    <Link
      to="/"
      aria-label="PL-Dashboard home"
      className="flex h-11 shrink-0 items-center gap-2.5 justify-self-start font-heading text-lg font-bold tracking-tight whitespace-nowrap"
    >
      <span aria-hidden className="size-5 bg-mark" />
      <span className="max-[30rem]:hidden">PL-Dashboard</span>
      <span className="min-[30rem]:hidden">PL</span>
    </Link>
  )
}

/** The sections, centred, with a red rule that slides to the current one. */
function MainNav({ saved, pathname }: { saved: number; pathname: string }) {
  const { current, items } = useNav()
  const listRef = useRef<HTMLUListElement>(null)
  const barRef = useRef<HTMLSpanElement>(null)
  const placed = useRef(false)

  useLayoutEffect(() => {
    const list = listRef.current
    const bar = barRef.current
    if (!list || !bar) return
    function place(animate: boolean) {
      const current = list!.querySelector<HTMLElement>('a[aria-current="page"]')
      if (!current) {
        gsap.set(bar, { autoAlpha: 0 })
        placed.current = false
        return
      }
      const to = { x: current.offsetLeft + 12, scaleX: Math.max(current.offsetWidth - 24, 0), autoAlpha: 1 }
      if (animate && placed.current && motionAllowed()) gsap.to(bar, { ...to, duration: 0.32, ease: 'power3.out' })
      else gsap.set(bar, to)
      placed.current = true
    }
    place(true)
    const onResize = () => place(false)
    window.addEventListener('resize', onResize)
    return () => window.removeEventListener('resize', onResize)
  }, [pathname, saved, current])

  return (
    <nav aria-label="Main" className="justify-self-center max-[60rem]:hidden">
      <ul ref={listRef} className="relative flex items-center gap-1">
        {items.map((item) => (
          <li key={item.to}>
            <NavLink
              to={item.to}
              aria-label={item.to === '/shortlist' ? shortlistLabel(saved) : undefined}
              className={({ isActive }) =>
                cn(
                  'flex h-11 items-center gap-2 px-3 text-sm transition-colors duration-120 ease-out motion-reduce:transition-none',
                  isActive ? 'text-foreground' : 'text-muted-foreground hover:text-foreground',
                )}
            >
              {item.label}
              {/* The space keeps "Shortlist 2" two words, so the visible text is part of the name. */}
              {item.to === '/shortlist' && saved > 0 && ' '}
              {item.to === '/shortlist' && saved > 0 && (
                <span aria-hidden className="min-w-5 bg-muted px-1.5 text-center text-xs leading-5 tabular-nums text-ink-2">
                  {saved}
                </span>
              )}
            </NavLink>
          </li>
        ))}
        <span
          ref={barRef}
          aria-hidden
          className="pointer-events-none invisible absolute bottom-1 left-0 h-0.5 w-px origin-left bg-mark"
        />
      </ul>
    </nav>
  )
}

/** Under 60rem the sections move into a sheet that slides in from the right, with big rows. */
function SheetMenu({ saved }: { saved: number }) {
  const [open, setOpen] = useState(false)
  const { items } = useNav()
  const accountLink = useAccountLink()
  const panelRef = useRef<HTMLDivElement>(null)

  function onOpenAutoFocus() {
    if (panelRef.current && motionAllowed()) {
      gsap.from(panelRef.current, { xPercent: 100, duration: 0.32, ease: 'power3.out', clearProps: 'transform' })
    }
  }

  return (
    <Dialog.Root open={open} onOpenChange={setOpen}>
      <Dialog.Trigger asChild>
        <Button variant="ghost" size="icon" className="min-[60rem]:hidden" aria-label="Menu">
          <Menu aria-hidden className="size-5" />
        </Button>
      </Dialog.Trigger>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-foreground/60" />
        <Dialog.Content
          ref={panelRef}
          onOpenAutoFocus={onOpenAutoFocus}
          aria-describedby={undefined}
          className="fixed inset-y-0 right-0 z-50 flex w-[min(22rem,88vw)] flex-col bg-background p-4 outline-none"
        >
          <div className="flex items-center justify-between">
            <Dialog.Title className="pl-2 text-lg font-semibold tracking-tight">Menu</Dialog.Title>
            <Dialog.Close asChild>
              <Button variant="ghost" size="icon" aria-label="Close menu"><X aria-hidden className="size-5" /></Button>
            </Dialog.Close>
          </div>
          <nav aria-label="Main" className="mt-6">
            <ul className="flex flex-col gap-1">
              {items.map((item) => (
                <li key={item.to}>
                  <NavLink
                    to={item.to}
                    onClick={() => setOpen(false)}
                    aria-label={item.to === '/shortlist' ? shortlistLabel(saved) : undefined}
                    className={({ isActive }) => cn(
                      'flex h-14 items-center justify-between border-l-4 px-4 text-lg',
                      isActive ? 'border-mark bg-muted text-foreground' : 'border-transparent text-ink-2 hover:bg-muted hover:text-foreground',
                    )}
                  >
                    {item.label}
                    {item.to === '/shortlist' && saved > 0 && (
                      <span className="min-w-6 bg-accent px-2 text-center text-sm leading-6 tabular-nums text-ink-2">{saved}</span>
                    )}
                  </NavLink>
                </li>
              ))}
            </ul>
          </nav>
          <div className="mt-auto flex flex-col items-start gap-4">
            {accountLink && (
              <Button asChild variant="outline">
                <Link to={accountLink.to} onClick={() => setOpen(false)}><CircleUser aria-hidden />{accountLink.label}</Link>
              </Button>
            )}
            <ModeSwitch />
            <DataLine />
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  )
}
