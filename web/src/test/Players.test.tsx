import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { compareSelection } from '@/state/compare'
import { shortlist } from '@/state/shortlist'
import { fakeApi, makeSquad } from '@/test/fixtures/api'
import { renderApp } from '@/test/render'

const location = () => screen.getByTestId('location').textContent

beforeEach(() => {
  localStorage.clear()
  sessionStorage.clear()
  shortlist.reset()
  compareSelection.reset()
})
afterEach(() => vi.restoreAllMocks())

const rows = () => within(screen.getByRole('table')).getAllByRole('row').slice(1)

describe('player directory', () => {
  it('lists active players by name with age and minutes, and says how many', async () => {
    fakeApi(makeSquad(12))
    renderApp('/players')
    expect(await screen.findByRole('table')).toBeInTheDocument()
    expect(rows()).toHaveLength(11) // player 10 is no longer listed
    expect(screen.getByText(/showing/i)).toHaveTextContent('Showing 1 to 11 of 11 players')
    expect(within(rows()[1]).getByRole('link', { name: 'Player 002' })).toHaveAttribute('href', '/players/2')
    expect(rows()[1]).toHaveTextContent('BET, Defender')
    expect(within(rows()[1]).getAllByRole('cell')[2]).toHaveTextContent(/^90$/)
    expect(within(rows()[2]).getByText(/missing from the data/i)).toBeInTheDocument()
    expect(document.title).toBe('Players, PL-Dashboard')
  })

  it('shows loading, then the table', async () => {
    fakeApi(makeSquad(3))
    renderApp('/players')
    expect(screen.getByText('Loading players')).toBeInTheDocument()
    expect(await screen.findByRole('table')).toBeInTheDocument()
  })

  it('reads its filters from the URL and sends them to the API', async () => {
    const api = fakeApi(makeSquad(20))
    renderApp('/players?position=MID&club=1&inactive=1&q=player')
    await screen.findByRole('table')
    const sent = api.playerCalls().at(-1)!.searchParams
    expect(sent.getAll('position')).toEqual(['MID'])
    expect(sent.getAll('club')).toEqual(['1'])
    expect(sent.get('include_inactive')).toBe('true')
    expect(sent.get('q')).toBe('player')
    expect(screen.getByRole('button', { name: 'Midfielders' })).toHaveAttribute('aria-pressed', 'true')
    const active = screen.getByRole('list', { name: /active filters/i })
    expect(active).toHaveTextContent('Midfielders')
    expect(await within(active).findByText('Alpha Town')).toBeInTheDocument()
  })

  it('ignores malformed URL values', async () => {
    const api = fakeApi(makeSquad(4))
    renderApp('/players?position=XYZ&club=abc&page=-3')
    await screen.findByRole('table')
    const sent = api.playerCalls().at(-1)!.searchParams
    expect(sent.getAll('position')).toEqual([])
    expect(sent.getAll('club')).toEqual([])
    expect(sent.get('offset')).toBeNull()
  })

  it('toggles positions into the URL and back to page 1', async () => {
    fakeApi(makeSquad(120))
    renderApp('/players?page=2')
    await screen.findByRole('table')
    await userEvent.click(screen.getByRole('button', { name: 'Forwards' }))
    expect(location()).toBe('/players?position=FWD')
    await userEvent.click(screen.getByRole('button', { name: 'Forwards' }))
    expect(location()).toBe('/players')
  })

  it('searches by name after a pause, and follows the header search', async () => {
    const api = fakeApi(makeSquad(30))
    renderApp('/players')
    await screen.findByRole('table')
    await userEvent.type(screen.getByRole('searchbox', { name: 'Search by name' }), '01')
    await vi.waitFor(() => expect(location()).toBe('/players?q=01'))
    await vi.waitFor(() => expect(rows()).toHaveLength(11)) // 001 and 010 to 019; searches include players no longer listed
    expect(api.playerCalls().some((u) => u.searchParams.get('q') === '0')).toBe(false)

    const header = screen.getByRole('searchbox', { name: 'Search players' })
    await userEvent.type(header, '02{Enter}')
    expect(location()).toBe('/players?q=02')
    expect(screen.getByRole('searchbox', { name: 'Search by name' })).toHaveValue('02')
  })

  it('filters by club from the picker', async () => {
    fakeApi(makeSquad(8))
    renderApp('/players')
    await screen.findByRole('table')
    await vi.waitFor(() => expect(screen.getByRole('button', { name: 'Clubs' })).toBeEnabled())
    await userEvent.click(screen.getByRole('button', { name: 'Clubs' }))
    await userEvent.click(await screen.findByRole('checkbox', { name: /beta united/i }))
    expect(location()).toBe('/players?club=2')
    expect(screen.getByRole('button', { name: 'Clubs, 1 chosen' })).toBeInTheDocument()
  })

  it('includes players no longer listed on request, and clears every filter at once', async () => {
    fakeApi(makeSquad(12))
    renderApp('/players?position=GKP')
    await screen.findByRole('table')
    await userEvent.click(screen.getByRole('checkbox', { name: /include players no longer listed/i }))
    expect(location()).toBe('/players?position=GKP&inactive=1')
    await userEvent.click(screen.getByRole('button', { name: 'Clear all' }))
    expect(location()).toBe('/players')
  })

  it('pages through results 50 at a time', async () => {
    const api = fakeApi(makeSquad(120))
    renderApp('/players')
    await screen.findByRole('table')
    expect(screen.getByText(/showing/i)).toHaveTextContent('Showing 1 to 50 of 108 players')
    expect(screen.getByRole('button', { name: 'Previous' })).toBeDisabled()
    await userEvent.click(screen.getByRole('button', { name: 'Next' }))
    expect(location()).toBe('/players?page=2')
    await vi.waitFor(() => expect(screen.getByText(/showing/i)).toHaveTextContent('Showing 51 to 100 of 108 players'))
    expect(api.playerCalls().at(-1)!.searchParams.get('offset')).toBe('50')
    expect(screen.getByRole('navigation', { name: 'Pages' })).toHaveTextContent('Page 2 of 3')
  })

  it('says when nothing matches and offers to clear the filters', async () => {
    fakeApi(makeSquad(5))
    renderApp('/players?q=nobody')
    expect(await screen.findByRole('heading', { name: 'No players match' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Clear all filters' }))
    expect(location()).toBe('/players')
  })

  it('handles a page past the end', async () => {
    fakeApi(makeSquad(5))
    renderApp('/players?page=9')
    expect(await screen.findByRole('heading', { name: /past the end/i })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Go to the first page' }))
    expect(location()).toBe('/players')
  })

  it('shows an error with a retry when the API is down', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('Failed to fetch'))
    renderApp('/players')
    expect(await screen.findByRole('alert')).toHaveTextContent(/local API is not running/i)
    expect(screen.getByRole('button', { name: /try again/i })).toBeInTheDocument()
  })

  it('adds players to the comparison tray and the shortlist from the rows', async () => {
    fakeApi(makeSquad(4))
    renderApp('/players')
    await screen.findByRole('table')
    await userEvent.click(screen.getByRole('button', { name: 'Add Player 001 to comparison' }))
    await userEvent.click(screen.getByRole('button', { name: 'Add Player 002 to comparison' }))
    const tray = screen.getByRole('complementary', { name: /chosen for comparison/i })
    await userEvent.click(within(tray).getByRole('button', { name: /^compare$/i }))
    expect(location()).toBe('/compare?ids=1,2')

    await userEvent.click(screen.getByRole('link', { name: 'Players' }))
    await screen.findByRole('table')
    await userEvent.click(screen.getByRole('button', { name: 'Add Player 003 to shortlist' }))
    expect(shortlist.entries().map((e) => e.player_id)).toEqual(['3'])
    expect(screen.getByRole('link', { name: 'Shortlist, 1 saved' })).toBeInTheDocument()
  })
})
