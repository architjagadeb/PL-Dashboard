import { act, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { safeReturn } from '@/lib/accounts'
import { account } from '@/state/account'
import { shortlist } from '@/state/shortlist'
import { fakeApi, makeProfile, makeSquad } from './fixtures/api'
import { fakeSupabase } from './fixtures/supabase'
import { renderApp } from './render'

let fake = fakeSupabase()
vi.mock('@/lib/supabase', () => ({ connect: () => fake.client }))

const at = (id: string, day = 1) => ({ player_id: id, added_at: `2026-12-0${day}T00:00:00.000Z` })
const ids = () => shortlist.entries().map((e) => e.player_id)
const place = () => screen.getByTestId('location').textContent
const seed = (value: object) => localStorage.setItem('pl-dashboard.shortlist', JSON.stringify(value))

/** The app with accounts on; `as` is a stored session's user. */
function open(path: string, as?: string, mode: 'fan' | 'scout' = 'scout') {
  if (as) {
    localStorage.setItem('pl-dashboard.account', '{}')
    fake.signIn(as)
  }
  return renderApp(path, mode)
}

beforeEach(() => {
  localStorage.clear()
  sessionStorage.clear()
  vi.stubEnv('VITE_SUPABASE_URL', 'https://project.supabase.co')
  vi.stubEnv('VITE_SUPABASE_PUBLISHABLE_KEY', 'sb_publishable_test')
  vi.stubEnv('VITE_SIGN_IN_METHODS', 'google,x,email,password')
  vi.stubEnv('VITE_CONTACT', 'hello@example.com')
  fake = fakeSupabase()
  account.reset()
  shortlist.reset()
  const squad = makeSquad(5)
  fakeApi(squad, { 1: makeProfile(squad[0]) })
})
afterEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllEnvs()
  account.reset()
  shortlist.reset()
})

describe('what is locked', () => {
  it.each([
    ['/map', 'Sign in to use the player map'],
    ['/shortlist', 'Sign in to use your shortlist'],
    ['/players/1/percentiles', 'Sign in to use percentiles'],
    ['/players/1/trends', 'Sign in to use trends'],
    ['/players/1/forecast', 'Sign in to use forecasts'],
    ['/account', 'Sign in to use your account'],
  ])('%s asks a signed-out visitor to sign in and remembers the page', async (path, title) => {
    open(path)
    await screen.findByRole('heading', { name: title })
    const main = screen.getByRole('main')
    expect(within(main).getByRole('link', { name: 'Sign in' })).toHaveAttribute('href', `/sign-in?next=${encodeURIComponent(path)}`)
    const locked = vi.mocked(fetch).mock.calls.map(([url]) => String(url)).filter((u) => /types|gameweeks|forecast/.test(u))
    expect(locked).toEqual([])
  })

  it('keeps fan pages open, and shows fan mode even if scout was chosen before', async () => {
    open('/players')
    await screen.findByRole('table')
    expect(screen.getByRole('button', { name: 'Fan' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.queryByRole('button', { name: /^Shortlist / })).not.toBeInTheDocument()
  })

  it('asks for a sign-in when scout mode is chosen, then opens it on the same page', async () => {
    open('/players?position=MID', undefined, 'fan')
    await userEvent.click(screen.getByRole('button', { name: 'Scout' }))
    expect(place()).toBe(`/sign-in?next=${encodeURIComponent('/players?position=MID')}`)
    await userEvent.click(await screen.findByRole('button', { name: 'Continue with Google' }))
    act(() => fake.signIn())
    await waitFor(() => expect(place()).toBe('/players?position=MID'))
    expect(screen.getByRole('button', { name: 'Scout' })).toHaveAttribute('aria-pressed', 'true')
  })

  it('sends the token with scout data only', async () => {
    open('/map', 'user-1')
    await waitFor(() => expect(vi.mocked(fetch).mock.calls.some(([u]) => String(u).includes('/types'))).toBe(true))
    for (const [url, init] of vi.mocked(fetch).mock.calls) {
      const sent = new Headers(init?.headers).get('authorization')
      expect(sent).toBe(String(url).includes('/types') ? 'Bearer token-user-1' : null)
    }
  })

  it('has no account pages or links where the site has no accounts', async () => {
    vi.unstubAllEnvs()
    account.reset()
    open('/sign-in')
    await screen.findByRole('heading', { name: 'Page not found' })
    expect(screen.queryByRole('link', { name: 'Sign in' })).not.toBeInTheDocument()
  })
})

describe('the account button', () => {
  it('says "Sign in" to a visitor and returns them to their page', async () => {
    open('/players')
    expect(await screen.findByRole('link', { name: 'Sign in' })).toHaveAttribute('href', '/sign-in?next=%2Fplayers')
  })

  it('opens a menu with the address, the shortlist and sign out', async () => {
    fake.rows = [at('1'), at('2')]
    open('/players', 'user-1')
    await userEvent.click(await screen.findByRole('button', { name: 'Your account' }))
    const menu = await screen.findByRole('menu')
    expect(within(menu).getByText('user-1@example.com')).toBeInTheDocument()
    await waitFor(() => expect(within(menu).getByRole('menuitem', { name: 'Your shortlist 2' })).toHaveAttribute('href', '/shortlist'))
    await userEvent.click(within(menu).getByRole('menuitem', { name: 'Sign out' }))
    await waitFor(() => expect(place()).toBe('/'))
    expect(fake.calls).toContainEqual(['signout', { scope: 'local' }])
  })

  it('says when signing out did not work', async () => {
    fake.fail.auth = { message: 'raw text' }
    open('/players', 'user-1')
    await userEvent.click(await screen.findByRole('button', { name: 'Your account' }))
    await userEvent.click(await screen.findByRole('menuitem', { name: 'Sign out' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Signing out did not work')
    expect(account.get().status).toBe('in')
  })
})

describe('return addresses', () => {
  it.each([
    ['/map?position=DEF', '/map?position=DEF'], ['//evil.example', '/'], ['/\\evil.example', '/'], ['https://evil.example', '/'],
    ['javascript:alert(1)', '/'], ['/sign-in?next=/map', '/'], ['', '/'], [null, '/'], ['/a/..//evil.example', '/'], ['/\t/evil.example', '/'],
  ])('%s leads to %s', (next, to) => expect(safeReturn(next)).toBe(to))

  it('goes home after signing in with an address that points elsewhere', async () => {
    open('/sign-in?next=//evil.example', 'user-1')
    await waitFor(() => expect(place()).toBe('/'))
  })
})

describe('signing in', () => {
  it('shows only the methods that are set up', async () => {
    vi.stubEnv('VITE_SIGN_IN_METHODS', 'google')
    open('/sign-in')
    await screen.findByRole('button', { name: 'Continue with Google' })
    expect(screen.queryByRole('button', { name: 'Continue with X' })).not.toBeInTheDocument()
    expect(screen.queryByLabelText('Email address')).not.toBeInTheDocument()
  })

  it('says when a sign-in was cancelled or its link has run out', async () => {
    open('/sign-in?error=access_denied&error_code=otp_expired')
    expect(await screen.findByRole('alert')).toHaveTextContent('That code or link is wrong or has run out')
  })

  it('signs in with a password, and explains a wrong one', async () => {
    fake.fail.auth = { code: 'invalid_credentials', message: 'raw text' }
    open('/sign-in')
    await userEvent.type(await screen.findByLabelText('Email address'), 'a@example.com')
    await userEvent.type(screen.getByLabelText('Password'), 'secret')
    await userEvent.click(within(screen.getByRole('main')).getByRole('button', { name: 'Sign in' }))
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('That email and password do not match.'))
    expect(fake.calls).toEqual([['password', { email: 'a@example.com', password: 'secret', options: {} }]])
  })

  it('takes the code from the email, for a visitor who opened it elsewhere', async () => {
    open('/sign-in?next=/leaders')
    await userEvent.click(await screen.findByRole('button', { name: 'Email me a link instead' }))
    await userEvent.type(screen.getByLabelText('Email address'), 'a@example.com')
    await userEvent.click(screen.getByRole('button', { name: 'Email me a link' }))
    await userEvent.type(await screen.findByLabelText('Code from the email'), '123456')
    await userEvent.click(screen.getByRole('button', { name: 'Continue' }))
    await waitFor(() => expect(place()).toBe('/leaders'))
    expect(fake.calls.at(-1)).toEqual(['verify', { email: 'a@example.com', token: '123456', type: 'email' }])
  })

  it('resets a forgotten password', async () => {
    open('/sign-in')
    await userEvent.click(await screen.findByRole('button', { name: 'Forgot your password?' }))
    await userEvent.type(screen.getByLabelText('Email address'), 'a@example.com')
    await userEvent.click(screen.getByRole('button', { name: 'Email me a reset link' }))
    await userEvent.type(await screen.findByLabelText('Code from the email'), '123456')
    await userEvent.click(screen.getByRole('button', { name: 'Continue' }))
    await waitFor(() => expect(place()).toBe('/reset-password'))
    await userEvent.type(await screen.findByLabelText('New password'), 'a longer secret')
    await userEvent.click(screen.getByRole('button', { name: 'Save password' }))
    expect(await screen.findByText('Your new password is saved.')).toBeInTheDocument()
    expect(fake.calls.at(-1)).toEqual(['update', { password: 'a longer secret' }])
  })
})

describe('the shortlist in the account', () => {
  it('adds players saved in this browser at the first sign-in', async () => {
    fake.rows = [at('1', 1), at('3', 3)]
    seed({ version: 1, entries: [at('2', 2), at('3', 4)] })
    open('/players', 'user-1')
    await waitFor(() => expect(ids()).toEqual(['1', '2', '3']))
    expect(fake.calls).toEqual([['add', ['2']]])
    expect(shortlist.owner()).toBe('user-1')
  })

  it('does not bring back a player removed on another device', async () => {
    fake.rows = [at('1')]
    seed({ version: 1, entries: [at('1'), at('2')], owner: 'user-1' })
    open('/players', 'user-1')
    await waitFor(() => expect(ids()).toEqual(['1']))
    expect(fake.calls).toEqual([])
  })

  it('never gives one user another user’s list', async () => {
    seed({ version: 1, entries: [at('2')], owner: 'user-2' })
    open('/players', 'user-1')
    await waitFor(() => expect(ids()).toEqual([]))
    expect(fake.rows).toEqual([])
  })

  it('writes each change to the account, and keeps changes made while the list was loading', async () => {
    let release!: () => void
    fake.hold = new Promise((resolve) => { release = resolve })
    fake.rows = [at('1'), at('2', 2)]
    open('/players', 'user-1')
    await waitFor(() => expect(account.get().status).toBe('in'))
    act(() => { shortlist.add('5'); shortlist.add('2'); shortlist.remove('2') })
    release()
    await waitFor(() => expect(fake.rows.map((r) => r.player_id)).toEqual(['1', '5']))
    expect(ids()).toEqual(['1', '5'])
    act(() => shortlist.remove('1'))
    await waitFor(() => expect(fake.rows.map((r) => r.player_id)).toEqual(['5']))
  })

  it.each([
    [{ message: 'down' }, 'That player could not be saved to your account. Try again.'],
    [{ message: 'shortlist_full' }, 'A shortlist holds up to 500 players.'],
  ])('undoes a save the account refuses and says so', async (error, words) => {
    open('/players', 'user-1')
    await waitFor(() => expect(shortlist.owner()).toBe('user-1'))
    fake.fail.add = error
    act(() => shortlist.add('1'))
    expect(await screen.findByRole('alert')).toHaveTextContent(words)
    expect(ids()).toEqual([])
    expect(fake.calls.filter(([name]) => name === 'remove')).toEqual([])
    await userEvent.click(screen.getByRole('button', { name: 'Close' }))
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('puts a player back when the account cannot remove them', async () => {
    fake.rows = [at('1'), at('2', 2)]
    open('/players', 'user-1')
    await waitFor(() => expect(ids()).toEqual(['1', '2']))
    fake.fail.remove = { message: 'down' }
    act(() => shortlist.remove('1'))
    await screen.findByRole('alert')
    expect(ids()).toEqual(['1', '2'])
  })

  it('keeps the browser’s players if the account’s list cannot be loaded', async () => {
    fake.fail.list = { message: 'down' }
    seed({ version: 1, entries: [at('2')] })
    open('/players', 'user-1')
    expect(await screen.findByRole('alert')).toHaveTextContent('could not be loaded')
    expect(ids()).toEqual(['2'])
  })
})

describe('leaving', () => {
  it('signs out on this browser only and leaves no copy behind', async () => {
    fake.rows = [at('1')]
    open('/account', 'user-1')
    expect(await screen.findByText('Signed in as user-1@example.com')).toBeInTheDocument()
    await waitFor(() => expect(ids()).toEqual(['1']))
    await userEvent.click(screen.getByRole('button', { name: 'Sign out' }))
    await waitFor(() => expect(place()).toBe('/'))
    expect(fake.calls.at(-1)).toEqual(['signout', { scope: 'local' }])
    expect(ids()).toEqual([])
    expect(fake.rows).toHaveLength(1)
    expect(localStorage.getItem('pl-dashboard.shortlist')).not.toContain('player_id')
  })

  it('deletes the account only after a second press', async () => {
    open('/account', 'user-1')
    await userEvent.click(await screen.findByRole('button', { name: 'Delete account' }))
    expect(fake.calls).toEqual([])
    await userEvent.click(screen.getByRole('button', { name: 'Delete my account for good' }))
    await waitFor(() => expect(place()).toBe('/'))
    expect(fake.calls.map(([name]) => name)).toEqual(['rpc', 'signout'])
  })

  it('stays signed in and says so when the deletion fails', async () => {
    fake.fail.rpc = { message: 'down' }
    open('/account', 'user-1')
    await userEvent.click(await screen.findByRole('button', { name: 'Delete account' }))
    await userEvent.click(screen.getByRole('button', { name: 'Delete my account for good' }))
    await waitFor(() => expect(screen.getByRole('alert')).toHaveTextContent('could not be deleted'))
    expect(place()).toBe('/account')
  })
})
