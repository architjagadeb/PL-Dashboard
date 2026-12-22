import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { shortlist } from '@/state/shortlist'
import { fakeApi, makeSquad, REFERENCE } from '@/test/fixtures/api'
import { renderApp } from '@/test/render'

const location = () => screen.getByTestId('location').textContent

beforeEach(() => {
  localStorage.clear()
  shortlist.reset()
})
afterEach(() => vi.restoreAllMocks())

describe('landing page', () => {
  it('shows only facts the reference endpoint gives, as final numbers', async () => {
    fakeApi(makeSquad(4))
    renderApp('/')
    const strip = await screen.findByRole('region', { name: 'The data' })
    expect(await within(strip).findByText('Players listed')).toBeInTheDocument()
    expect(within(strip).getByText('Players listed').nextElementSibling).toHaveTextContent(/^4$/)
    expect(within(strip).getByText('Clubs').closest('div')).toHaveTextContent(String(REFERENCE.clubs.length))
    expect(within(strip).queryByText('Positions')).not.toBeInTheDocument()
    expect(within(strip).getByText('Latest gameweek').closest('div')).toHaveTextContent('2')
    expect(within(strip).getByText('Updated').closest('div')).toHaveTextContent('29 Aug 2026')
    expect(within(strip).queryByText(/statistics/i)).not.toBeInTheDocument()
  })

  it('takes the player total from the directory total', async () => {
    const api = fakeApi(makeSquad(12))
    renderApp('/')
    const strip = await screen.findByRole('region', { name: 'The data' })
    expect((await within(strip).findByText('Players listed')).nextElementSibling).toHaveTextContent(/^11$/) // one of 12 is no longer listed
    expect(api.playerCalls().some((u) => u.searchParams.get('limit') === '1' && !u.searchParams.has('q'))).toBe(true)
  })

  it('leaves the player total out when the directory request fails', async () => {
    const api = fakeApi(makeSquad(12))
    const serve = api.fetch.getMockImplementation()!
    api.fetch.mockImplementation((input, init) =>
      String(input).includes('/players?limit=1') ? Promise.reject(new TypeError('Failed to fetch')) : serve(input, init))
    renderApp('/')
    const strip = await screen.findByRole('region', { name: 'The data' })
    await vi.waitFor(() => expect(api.fetch.mock.calls.some(([u]) => String(u).includes('/players?limit=1'))).toBe(true))
    expect(within(strip).queryByText('Players listed')).not.toBeInTheDocument()
    expect(within(strip).getByText('Clubs')).toBeInTheDocument()
  })

  it('leaves the data strip out when the API cannot be reached', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('Failed to fetch'))
    renderApp('/')
    await screen.findByText(/data status unavailable/i)
    expect(screen.queryByRole('region', { name: 'The data' })).not.toBeInTheDocument()
  })

  it('has the two hero actions: browse, and find similar players through the search', async () => {
    fakeApi(makeSquad(12))
    renderApp('/')
    const hero = screen.getByRole('region', { name: /find statistical/i })
    expect(within(hero).getByRole('link', { name: 'Browse players' })).toHaveAttribute('href', '/players')
    await userEvent.click(within(hero).getByRole('button', { name: 'Find similar players' }))
    const search = screen.getByRole('combobox', { name: 'Search players' })
    expect(search).toHaveFocus()
    expect(search).toHaveAttribute('placeholder', 'Whose similar players?')
    await userEvent.keyboard('Player 01')
    await screen.findByRole('option', { name: /Player 010/ })
    await userEvent.keyboard('{ArrowDown}{Enter}')
    expect(location()).toMatch(/^\/players\/\d+\/similar$/)
  })

  it('shows who leads, who is in form and who is over or under their xG', async () => {
    const api = fakeApi(makeSquad(12))
    renderApp('/')
    const season = await screen.findByRole('region', { name: 'Season leaders' })
    expect(within(season).getAllByRole('heading', { level: 3 }).map((h) => h.textContent))
      .toEqual(['Goals', 'Assists', 'Expected goals', 'Expected assists', 'Tackles', 'Saves'])
    await vi.waitFor(() => expect(within(season).getAllByRole('link', { name: 'Player 012' })).toHaveLength(6))
    expect(within(season).getByRole('link', { name: 'All: Tackles, Season leaders' })).toHaveAttribute('href', '/leaders?metric=tackles')
    const form = screen.getByRole('region', { name: 'In form' })
    expect(within(form).getByRole('link', { name: 'All: Goals, In form' })).toHaveAttribute('href', '/leaders?metric=goals_scored&window=5')
    const finishing = screen.getByRole('region', { name: 'Finishing' })
    expect(await within(finishing).findByText('+12.00')).toBeInTheDocument()
    expect(within(finishing).getByText('-12.00')).toBeInTheDocument()
    const sent = api.calls.filter((u) => u.pathname === '/api/v1/leaders')
    expect(sent).toHaveLength(11)
    expect(sent.filter((u) => u.searchParams.get('window') === '5')).toHaveLength(3)
  })

  it('shows one error for the leaderboards when the API is down', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('Failed to fetch'))
    renderApp('/')
    expect(await screen.findAllByRole('alert')).toHaveLength(1)
  })

  it('links the position cards to the directory', () => {
    fakeApi(makeSquad(4))
    renderApp('/')
    const positions = screen.getByRole('navigation', { name: 'Browse by position' })
    expect(within(positions).getAllByRole('link').map((a) => [a.textContent, a.getAttribute('href')])).toEqual([
      ['Goalkeepers', '/players?position=GKP'], ['Defenders', '/players?position=DEF'],
      ['Midfielders', '/players?position=MID'], ['Forwards', '/players?position=FWD'],
    ])
  })

  it('offers a way to start when the shortlist is empty', () => {
    fakeApi(makeSquad(4))
    renderApp('/')
    const section = screen.getByRole('region', { name: 'Shortlist' })
    expect(within(section).getByText('No players saved yet')).toBeInTheDocument()
    expect(within(section).getByRole('link', { name: 'Browse players' })).toHaveAttribute('href', '/players')
  })

  it('footer: what was built, who by, and their links', () => {
    vi.stubEnv('VITE_CONTACT', 'hello@example.com')
    fakeApi(makeSquad(4))
    renderApp('/')
    const footer = screen.getByRole('contentinfo')
    expect(within(footer).getAllByRole('heading').map((h) => h.textContent)).toEqual(['What I built', 'About me', 'My links'])
    expect(within(footer).getByText(/not connected to the Premier League/)).toBeInTheDocument()
    const links = within(footer).getAllByRole('link')
    expect(links.map((a) => a.textContent)).toEqual(['Portfolio', 'Buy me a coffee', 'Email me'])
    expect(links[2]).toHaveAttribute('href', 'mailto:hello@example.com')
    vi.unstubAllEnvs()
  })
})
