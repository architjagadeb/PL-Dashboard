import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { api } from '@/api/client'
import { compareSelection } from '@/state/compare'
import { shortlist } from '@/state/shortlist'
import { fakeApi, makeSquad } from '@/test/fixtures/api'
import { renderApp } from '@/test/render'

beforeEach(() => {
  localStorage.clear()
  sessionStorage.clear()
  shortlist.reset()
  compareSelection.reset()
})
afterEach(() => vi.restoreAllMocks())

const location = () => screen.getByTestId('location').textContent
const rows = () => within(screen.getByRole('table')).getAllByRole('row').slice(1)

describe('shortlist page', () => {
  it('shows an empty state with the way to fill it (AC-090, AC-129)', async () => {
    fakeApi(makeSquad(3))
    renderApp('/shortlist')
    expect(screen.getByRole('heading', { name: 'No players saved yet' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Browse players' })).toHaveAttribute('href', '/players')
    expect(document.title).toBe('Shortlist, PL-Dashboard')
  })

  it('shows saved players in saved order, looked up by ID (AC-085)', async () => {
    const api = fakeApi(makeSquad(5))
    shortlist.add('3', new Date('2026-12-01T10:00:00Z'))
    shortlist.add('1', new Date('2026-12-02T10:00:00Z'))
    renderApp('/shortlist')
    await screen.findByRole('table')
    expect(rows().map((r) => within(r).getByRole('link').textContent)).toEqual(['Player 003', 'Player 001'])
    expect(rows()[0]).toHaveTextContent('1 Dec 2026')
    expect(screen.getByText(/2 saved players, kept in this browser only/)).toBeInTheDocument()
    const lookups = api.calls.filter((u) => u.pathname === '/api/v1/lookup/players')
    expect(lookups.at(-1)!.searchParams.getAll('player_id').sort()).toEqual(['1', '3'])
  })

  it('handles saved IDs no longer in the data without failing (AC-091)', async () => {
    fakeApi(makeSquad(2))
    shortlist.add('1')
    shortlist.add('404')
    renderApp('/shortlist')
    await screen.findByRole('table')
    expect(rows()[1]).toHaveTextContent('Not in the current data')
    expect(rows()[1]).toHaveTextContent('Saved player ID 404 no longer matches a player.')
    expect(within(rows()[1]).queryByRole('checkbox')).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Remove Player 404 from the shortlist' }))
    expect(shortlist.entries().map((e) => e.player_id)).toEqual(['1'])
  })

  it('removes a player, with undo restoring it in place (AC-087)', async () => {
    fakeApi(makeSquad(4))
    ;['1', '2', '3'].forEach((id) => shortlist.add(id))
    renderApp('/shortlist')
    await screen.findByRole('table')
    await userEvent.click(screen.getByRole('button', { name: 'Remove Player 002 from the shortlist' }))
    expect(rows()).toHaveLength(2)
    expect(screen.getByText('Removed Player 002 from the shortlist.')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Undo' }))
    expect(shortlist.entries().map((e) => e.player_id)).toEqual(['1', '2', '3'])
    expect(screen.queryByText(/removed player 002/i)).not.toBeInTheDocument()
  })

  it('sends 2 to 4 chosen players to compare', async () => {
    fakeApi(makeSquad(6))
    ;['1', '2', '3', '4', '5'].forEach((id) => shortlist.add(id))
    renderApp('/shortlist')
    await screen.findByRole('table')
    const button = screen.getByRole('button', { name: 'Compare chosen' })
    expect(button).toBeDisabled()
    for (const id of ['001', '002', '003', '004', '005']) {
      await userEvent.click(screen.getByRole('checkbox', { name: `Choose Player ${id} to compare` }))
    }
    expect(button).toBeDisabled()
    expect(screen.getByText('Choose at most 4 to compare')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('checkbox', { name: 'Choose Player 005 to compare' }))
    expect(button).toBeEnabled()
    await userEvent.click(button)
    expect(location()).toBe('/compare?ids=1,2,3,4')
  })

  it('shows an error with a retry when the lookup fails', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('Failed to fetch'))
    shortlist.add('1')
    renderApp('/shortlist')
    expect(await screen.findByRole('alert')).toHaveTextContent(/local API is not running/i)
  })
})

describe('home shortlist preview', () => {
  it('invites saving when the shortlist is empty', () => {
    fakeApi(makeSquad(2))
    renderApp('/')
    expect(screen.getByText(/no players saved yet/i)).toBeInTheDocument()
  })

  it('shows the five most recent saves, newest first', async () => {
    fakeApi(makeSquad(8))
    ;['1', '2', '3', '4', '5', '6'].forEach((id) => shortlist.add(id))
    renderApp('/')
    const section = screen.getByRole('region', { name: 'Shortlist' })
    await within(section).findByRole('link', { name: 'Player 006' })
    expect(within(section).getAllByRole('listitem').map((li) => li.textContent?.slice(0, 10)))
      .toEqual(['Player 006', 'Player 005', 'Player 004', 'Player 003', 'Player 002'])
    expect(within(section).getByRole('link', { name: 'All 6 saved' })).toHaveAttribute('href', '/shortlist')
  })
})

describe('lookup client', () => {
  it('splits long ID lists into requests of at most 100 and merges them in order', async () => {
    fakeApi(makeSquad(250))
    const ids = Array.from({ length: 230 }, (_, i) => String(i + 1))
    const result = await api.lookup(ids)
    expect(result.found.map((p) => p.player_id)).toEqual(ids)
    const calls = (globalThis.fetch as unknown as { mock: { calls: unknown[][] } }).mock.calls
    expect(calls.map((c) => new URL(String(c[0]), 'http://x').searchParams.getAll('player_id').length)).toEqual([100, 100, 30])
  })
})
