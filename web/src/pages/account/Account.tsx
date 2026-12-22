import { type FormEvent, useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { Field } from '@/components/account/Field'
import { RequireAccount } from '@/components/account/RequireAccount'
import { Button } from '@/components/ui/button'
import { signInMethods } from '@/lib/accounts'
import { signInProblem } from '@/lib/sign-in-errors'
import { useDocumentTitle } from '@/lib/title'
import { PASSWORD_MIN, Problem } from '@/pages/account/SignIn'
import { account, useAccount } from '@/state/account'

export function AccountPage() {
  return (
    <RequireAccount tool="your account" does="Here you can sign out or delete the account.">
      <Details />
    </RequireAccount>
  )
}

function Details() {
  useDocumentTitle('Your account')
  const user = useAccount()
  const navigate = useNavigate()
  const [asking, setAsking] = useState(false)
  const [busy, setBusy] = useState(false)
  const [problem, setProblem] = useState<string | null>(null)

  async function leave(remove: boolean) {
    setProblem(null)
    setBusy(true)
    try {
      const client = await account.supabase()
      if (remove) {
        const { error } = await client.rpc('delete_own_account')
        if (error) throw error
      }
      // This browser only: other devices stay signed in. After a deletion the server has nothing to end.
      const { error } = await client.auth.signOut({ scope: 'local' })
      if (error && !remove) throw error
      navigate('/')
    } catch {
      setProblem(remove ? 'Your account could not be deleted. Try again in a moment.' : 'Signing out did not work. Try again in a moment.')
      setBusy(false)
    }
  }

  return (
    <div className="max-w-2xl space-y-12">
      <header>
        <h1 className="text-title">Your account</h1>
        <p className="mt-2 break-words text-ink-2">
          {user.status === 'in' && user.email ? `Signed in as ${user.email}` : 'Signed in'}
        </p>
      </header>
      <Problem>{problem}</Problem>
      <div className="flex flex-wrap gap-3">
        <Button disabled={busy} onClick={() => leave(false)}>Sign out</Button>
        {signInMethods().includes('password') && <Button asChild variant="outline"><Link to="/reset-password">Set a new password</Link></Button>}
      </div>
      <section aria-labelledby="delete-title">
        <h2 id="delete-title" className="text-section">Delete your account</h2>
        <p className="mt-2 max-w-prose text-ink-2">
          This removes your email address, your sign-in and your shortlist. It cannot be undone. Export the shortlist first if you want to keep it.
        </p>
        <div className="mt-5 flex flex-wrap gap-3">
          {asking ? (
            <>
              <Button variant="destructive" disabled={busy} onClick={() => leave(true)}>Delete my account for good</Button>
              <Button variant="ghost" disabled={busy} onClick={() => setAsking(false)}>Keep it</Button>
            </>
          ) : <Button variant="destructive" onClick={() => setAsking(true)}>Delete account</Button>}
        </div>
      </section>
    </div>
  )
}

export function ResetPassword() {
  return (
    <RequireAccount tool="your account" does="Ask for a new reset email on the sign-in page, then use its link or code.">
      <NewPassword />
    </RequireAccount>
  )
}

function NewPassword() {
  useDocumentTitle('Set a new password')
  const [secret, setSecret] = useState('')
  const [busy, setBusy] = useState(false)
  const [done, setDone] = useState(false)
  const [problem, setProblem] = useState<string | null>(null)

  async function submit(event: FormEvent) {
    event.preventDefault()
    setProblem(null)
    setBusy(true)
    try {
      const { error } = await (await account.supabase()).auth.updateUser({ password: secret })
      if (error) throw error
      setDone(true)
    } catch (error) {
      setProblem(signInProblem(error))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="max-w-md space-y-6">
      <h1 className="text-title">Set a new password</h1>
      <Problem>{problem}</Problem>
      {done ? (
        <div role="status">
          <p className="text-ink-2">Your new password is saved.</p>
          <Button asChild className="mt-5"><Link to="/">Go to the home page</Link></Button>
        </div>
      ) : (
        <form onSubmit={submit} className="space-y-5">
          <Field
            label="New password" type="password" autoComplete="new-password" minLength={PASSWORD_MIN}
            hint={`At least ${PASSWORD_MIN} characters.`} value={secret} onChange={(e) => setSecret(e.target.value)}
          />
          <Button type="submit" disabled={busy}>{busy ? 'One moment' : 'Save password'}</Button>
        </form>
      )}
    </div>
  )
}
