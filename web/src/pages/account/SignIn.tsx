import { type FormEvent, type ReactNode, useEffect, useState } from 'react'
import { Link, Navigate, useSearchParams } from 'react-router'
import { AlertTriangle } from 'lucide-react'
import { Field } from '@/components/account/Field'
import { Turnstile } from '@/components/account/Turnstile'
import { PageLoading } from '@/components/scout/states'
import { Button } from '@/components/ui/button'
import { safeReturn, signInMethods, turnstileKey } from '@/lib/accounts'
import { signInProblem } from '@/lib/sign-in-errors'
import { useDocumentTitle } from '@/lib/title'
import { account, useAccount } from '@/state/account'

type Task = 'sign-in' | 'create' | 'link' | 'forgot'
type CodeKind = 'email' | 'signup' | 'recovery'
export const PASSWORD_MIN = 10

export function SignIn() {
  useDocumentTitle('Sign in')
  const [params] = useSearchParams()
  const { status } = useAccount()
  const named = params.get('next')
  // Back from Google, X or an email, the address no longer names the page: this tab remembers it.
  const next = safeReturn(named ?? account.returnTo())
  const cameBack = params.get('error_code') ?? params.get('error')
  const [problem, setProblem] = useState<string | null>(cameBack ? signInProblem(cameBack) : null)
  useEffect(() => { if (named !== null) account.rememberReturn(safeReturn(named)) }, [named])

  if (status === 'in') return <Navigate to={next} replace />
  // Coming back with a code: the page would otherwise flash its buttons before moving on.
  if (status === 'loading') return <PageLoading />

  // A code that could not be used leaves the visitor signed out without a word from the service.
  const shown = problem ?? (params.has('code') ? signInProblem(null) : null)
  const methods = signInMethods()
  const emails = methods.includes('email') || methods.includes('password')
  const providers = methods.filter((m) => m === 'google' || m === 'x')

  async function provider(name: 'google' | 'x') {
    setProblem(null)
    try {
      const { error } = await (await account.supabase()).auth.signInWithOAuth({
        provider: name, options: { redirectTo: `${window.location.origin}/sign-in` },
      })
      if (error) throw error
    } catch (error) {
      setProblem(signInProblem(error))
    }
  }

  return (
    <div className="grid grid-cols-[minmax(0,7fr)_minmax(0,5fr)] gap-x-16 gap-y-10 max-[60rem]:grid-cols-1">
      <header>
        <h1 className="text-display">Sign in for the scout tools</h1>
        <p className="mt-5 max-w-lg text-lg text-ink-2">
          The player map, trends, forecasts, extra filters, and a shortlist that follows you to any device.
        </p>
        <p className="mt-3 max-w-lg text-ink-2">
          New here? {providers.length > 0 ? 'Signing in for the first time creates your free account.' : 'An account is free.'} Fan mode stays open without one.
        </p>
      </header>
      <div className="max-w-md space-y-6">
        <Problem>{shown}</Problem>
        {providers.length > 0 && (
          <div className="space-y-3">
            {providers.map((name) => (
              <Button key={name} variant="outline" className="h-12 w-full gap-3 text-base" onClick={() => provider(name)}>
                {name === 'google' && <img src="/google.svg" alt="" className="size-5" />}
                Continue with {name === 'google' ? 'Google' : 'X'}
              </Button>
            ))}
          </div>
        )}
        {providers.length > 0 && emails && <p className="text-sm text-muted-foreground">Or use your email address</p>}
        {emails && <EmailForm link={methods.includes('email')} password={methods.includes('password')} onProblem={setProblem} />}
        <p className="text-sm text-muted-foreground">
          By signing in you accept the <Text to="/terms">terms</Text>. The <Text to="/privacy">privacy page</Text> says what is kept.
        </p>
      </div>
    </div>
  )
}

const TASKS: Record<Task, { title: string; button: string }> = {
  'sign-in': { title: 'Sign in with a password', button: 'Sign in' },
  create: { title: 'Create an account', button: 'Create account' },
  link: { title: 'Get a sign-in email', button: 'Email me a link' },
  forgot: { title: 'Reset your password', button: 'Email me a reset link' },
}

function EmailForm({ link, password, onProblem }: { link: boolean; password: boolean; onProblem: (p: string | null) => void }) {
  const [task, setTask] = useState<Task>(password ? 'sign-in' : 'link')
  const [email, setEmail] = useState('')
  const [secret, setSecret] = useState('')
  const [captcha, setCaptcha] = useState<string | null>(null)
  const [attempt, setAttempt] = useState(0)
  const [busy, setBusy] = useState(false)
  const [sent, setSent] = useState<CodeKind | null>(null)
  const guarded = turnstileKey() !== ''

  function choose(next: Task) {
    onProblem(null)
    setSecret('')
    setTask(next)
  }

  async function submit(event: FormEvent) {
    event.preventDefault()
    onProblem(null)
    setBusy(true)
    const captchaToken = captcha ?? undefined
    const here = window.location.origin
    try {
      const { auth } = await account.supabase()
      const { error } = task === 'sign-in' ? await auth.signInWithPassword({ email, password: secret, options: { captchaToken } })
        : task === 'create' ? await auth.signUp({ email, password: secret, options: { captchaToken, emailRedirectTo: `${here}/sign-in` } })
          : task === 'link' ? await auth.signInWithOtp({ email, options: { captchaToken, emailRedirectTo: `${here}/sign-in` } })
            : await auth.resetPasswordForEmail(email, { captchaToken, redirectTo: `${here}/reset-password` })
      if (error) throw error
      if (task === 'create') setSent('signup')
      if (task === 'link') setSent('email')
      if (task === 'forgot') setSent('recovery')
    } catch (error) {
      onProblem(signInProblem(error))
    } finally {
      setBusy(false)
      setCaptcha(null)
      setAttempt((n) => n + 1) // a pass works once
    }
  }

  if (sent) return <CodeForm email={email} kind={sent} onProblem={onProblem} onBack={() => { setSent(null); onProblem(null) }} />

  const needsPassword = task === 'sign-in' || task === 'create'
  return (
    <form onSubmit={submit} className="space-y-5">
      <h2 className="text-section">{TASKS[task].title}</h2>
      <Field label="Email address" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} />
      {needsPassword && (
        <Field
          label="Password"
          type="password"
          autoComplete={task === 'create' ? 'new-password' : 'current-password'}
          minLength={task === 'create' ? PASSWORD_MIN : undefined}
          hint={task === 'create' ? `At least ${PASSWORD_MIN} characters.` : undefined}
          value={secret}
          onChange={(e) => setSecret(e.target.value)}
        />
      )}
      {guarded && (
        <Turnstile
          key={attempt}
          onToken={setCaptcha}
          onFail={() => onProblem('The check that you are human could not load. Reload the page, or turn off anything that blocks it.')}
        />
      )}
      <Button type="submit" className="h-11 px-6 text-base" disabled={busy || (guarded && !captcha)}>
        {busy ? 'One moment' : TASKS[task].button}
      </Button>
      <div className="flex flex-wrap gap-x-6 gap-y-2">
        {password && task !== 'sign-in' && <Other onClick={() => choose('sign-in')}>Sign in with a password</Other>}
        {password && task !== 'create' && <Other onClick={() => choose('create')}>Create an account</Other>}
        {link && task !== 'link' && <Other onClick={() => choose('link')}>Email me a link instead</Other>}
        {password && task === 'sign-in' && <Other onClick={() => choose('forgot')}>Forgot your password?</Other>}
      </div>
    </form>
  )
}

/** The email has a link and a code; the code also works when the email is opened on another device. */
function CodeForm({ email, kind, onProblem, onBack }: {
  email: string
  kind: CodeKind
  onProblem: (p: string | null) => void
  onBack: () => void
}) {
  const [code, setCode] = useState('')
  const [busy, setBusy] = useState(false)

  async function submit(event: FormEvent) {
    event.preventDefault()
    onProblem(null)
    setBusy(true)
    const before = account.returnTo()
    if (kind === 'recovery') account.rememberReturn('/reset-password')
    try {
      const { error } = await (await account.supabase()).auth.verifyOtp({ email, token: code.trim(), type: kind })
      if (error) throw error
    } catch (error) {
      if (kind === 'recovery') account.rememberReturn(before ?? '/')
      onProblem(signInProblem(error))
      setBusy(false)
    }
  }

  return (
    <form onSubmit={submit} className="space-y-5">
      <h2 className="text-section">Check your email</h2>
      <p role="status" className="text-ink-2">
        {kind === 'email' ? `We sent a message to ${email}.` : `If ${email} can be used for this, a message is on its way.`}{' '}
        Open its link in this browser, or type its code here.
      </p>
      <Field label="Code from the email" inputMode="numeric" autoComplete="one-time-code" pattern="\s*[0-9]{6,10}\s*" value={code} onChange={(e) => setCode(e.target.value)} />
      <Button type="submit" className="h-11 px-6 text-base" disabled={busy}>{busy ? 'One moment' : 'Continue'}</Button>
      <div><Other onClick={onBack}>Use a different address or method</Other></div>
    </form>
  )
}

function Other({ onClick, children }: { onClick: () => void; children: ReactNode }) {
  return <Button type="button" variant="link" onClick={onClick}>{children}</Button>
}

function Text({ to, children }: { to: string; children: ReactNode }) {
  return <Link to={to} className="text-foreground underline underline-offset-4">{children}</Link>
}

export function Problem({ children }: { children: string | null }) {
  return (
    <div role="alert">
      {children && (
        <p className="flex items-start gap-3 bg-muted p-4">
          <AlertTriangle aria-hidden className="mt-0.5 size-5 shrink-0" />
          {children}
        </p>
      )}
    </div>
  )
}
