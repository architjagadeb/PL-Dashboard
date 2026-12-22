import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router'
import { DropdownMenu } from 'radix-ui'
import { Bookmark, CircleUser, LogOut, Settings } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { signInHref } from '@/lib/accounts'
import { cn } from '@/lib/utils'
import { account, useAccount } from '@/state/account'
import { useShortlist } from '@/state/shortlist'

/** The sign-in page, returning to the page the visitor is on. */
function useSignInHref() {
  const { pathname, search } = useLocation()
  return pathname === '/sign-in' ? pathname + search : signInHref(pathname + search)
}

/** The first letter of the email address. The name and picture Google sends are not used (see /privacy). */
function Initial({ email, className }: { email: string; className?: string }) {
  return (
    <span aria-hidden className={cn('grid size-9 shrink-0 place-items-center bg-primary font-semibold text-primary-foreground', className)}>
      {email ? email[0].toUpperCase() : <CircleUser className="size-5" />}
    </span>
  )
}

const ITEM = 'flex h-11 cursor-default items-center gap-3 px-4 text-sm text-ink-2 outline-none data-highlighted:bg-accent data-highlighted:text-foreground data-disabled:opacity-55 [&_svg]:size-4 [&_svg]:shrink-0'

/** In the navbar: "Sign in", or the user's initial with a menu. Nothing where the site has no accounts. */
export function AccountMenu({ className }: { className?: string }) {
  const user = useAccount()
  const saved = useShortlist().length
  const navigate = useNavigate()
  const signIn = useSignInHref()
  const [busy, setBusy] = useState(false)
  const [failed, setFailed] = useState(false)
  if (user.status === 'off') return null
  if (user.status === 'out') {
    return <Button asChild variant="outline" className={className}><Link to={signIn}>Sign in</Link></Button>
  }
  if (user.status !== 'in') return <span aria-hidden className={cn('size-9 shrink-0 bg-muted', className)} />

  async function leave(event: Event) {
    event.preventDefault() // the menu stays open until it has worked, or to say that it has not
    setBusy(true)
    setFailed(false)
    try {
      await account.signOut()
      navigate('/')
    } catch {
      setFailed(true)
    } finally {
      setBusy(false)
    }
  }

  return (
    <DropdownMenu.Root modal={false} onOpenChange={() => setFailed(false)}>
      <DropdownMenu.Trigger asChild>
        <Button size="icon" aria-label="Your account" className={cn('font-semibold', className)}><Initial email={user.email} className="size-full" /></Button>
      </DropdownMenu.Trigger>
      <DropdownMenu.Portal>
        <DropdownMenu.Content align="end" sideOffset={10} className="z-50 w-72 border-t-2 border-foreground bg-muted pb-2">
          <DropdownMenu.Label className="px-4 py-3 text-sm">
            <span className="block text-muted-foreground">Signed in as</span>
            <span className="block font-medium break-words">{user.email || 'your account'}</span>
          </DropdownMenu.Label>
          <DropdownMenu.Item asChild className={ITEM}>
            <Link to="/shortlist"><Bookmark aria-hidden />Your shortlist{' '}<span className="ml-auto tabular-nums">{saved}</span></Link>
          </DropdownMenu.Item>
          <DropdownMenu.Item asChild className={ITEM}>
            <Link to="/account"><Settings aria-hidden />Account settings</Link>
          </DropdownMenu.Item>
          <DropdownMenu.Item className={ITEM} disabled={busy} onSelect={leave}><LogOut aria-hidden />Sign out</DropdownMenu.Item>
          {failed && <p role="alert" className="px-4 py-2 text-sm">Signing out did not work. Try again in a moment.</p>}
        </DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  )
}

/** The same in the phone menu, as one row. */
export function AccountRow({ onChoose }: { onChoose: () => void }) {
  const user = useAccount()
  const signIn = useSignInHref()
  if (user.status === 'out') return <Button asChild><Link to={signIn} onClick={onChoose}>Sign in</Link></Button>
  if (user.status !== 'in') return null
  return (
    <Link to="/account" onClick={onChoose} className="flex w-full min-w-0 items-center gap-3 bg-muted p-3 hover:bg-accent">
      <Initial email={user.email} />
      <span className="min-w-0">
        <span className="block font-medium">Your account</span>
        <span className="block truncate text-sm text-muted-foreground">{user.email}</span>
      </span>
    </Link>
  )
}
