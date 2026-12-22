import type { ReactNode } from 'react'
import { Link, useLocation } from 'react-router'
import { LockKeyhole } from 'lucide-react'
import { EmptyState, PageLoading } from '@/components/scout/states'
import { Button } from '@/components/ui/button'
import { signInHref } from '@/lib/accounts'
import { useDocumentTitle } from '@/lib/title'
import { useAccount } from '@/state/account'

/** A scout tool: the page itself for a signed-in user, otherwise what it does and how to get in. */
export function RequireAccount({ tool, does, tab = false, children }: {
  tool: string
  does: string
  /** Inside the player page, which already has its own h1 and title. */
  tab?: boolean
  children: ReactNode
}) {
  const { status } = useAccount()
  const { pathname, search } = useLocation()
  if (status === 'loading') return <PageLoading />
  if (status !== 'out') return children
  return (
    <>
      {!tab && <Title tool={tool} />}
      <EmptyState
        as={tab ? 'h2' : 'h1'}
        icon={LockKeyhole}
        title={`Sign in to use ${tool}`}
        action={<Button asChild><Link to={signInHref(pathname + search)}>Sign in</Link></Button>}
      >
        <p>{does}</p>
        <p>An account is free. Fan mode needs none.</p>
      </EmptyState>
    </>
  )
}

function Title({ tool }: { tool: string }) {
  useDocumentTitle(tool.charAt(0).toUpperCase() + tool.slice(1))
  return null
}
