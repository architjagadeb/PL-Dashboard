/**
 * Accounts are on when the build has a Supabase address and browser-safe key (ADR-0006). Without them,
 * as on the owner's own computer, nothing needs signing in. Read when called, so tests can set them.
 */
export type SignInMethod = 'google' | 'x' | 'email' | 'password'
const METHODS: SignInMethod[] = ['google', 'x', 'email', 'password']

export const accountsOn = () => Boolean(import.meta.env.VITE_SUPABASE_URL && import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY)

/** The sign-in methods that are set up, in the order shown. */
export function signInMethods(): SignInMethod[] {
  const named = String(import.meta.env.VITE_SIGN_IN_METHODS ?? 'google').split(',').map((m) => m.trim())
  return METHODS.filter((m) => named.includes(m))
}

export const contactAddress = (): string => import.meta.env.VITE_CONTACT ?? ''
export const turnstileKey = (): string => import.meta.env.VITE_TURNSTILE_KEY ?? ''

/** Only a path on this site: anything else ("//evil.example", "https:", a backslash) becomes the home page. */
export function safeReturn(next: string | null | undefined): string {
  if (!next || !next.startsWith('/')) return '/'
  try {
    const url = new URL(next, window.location.origin)
    if (url.origin !== window.location.origin || url.pathname.startsWith('//') || url.pathname === '/sign-in') return '/'
    return url.pathname + url.search + url.hash
  } catch {
    return '/'
  }
}

export const signInHref = (next: string) => `/sign-in?next=${encodeURIComponent(next)}`
