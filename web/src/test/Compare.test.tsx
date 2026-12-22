import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ProfileResponse } from '@/api/types'
import { compareSelection, parseCompareIds } from '@/state/compare'
import { shortlist } from '@/state/shortlist'
import { fakeApi, makeProfile } from '@/test/fixtures/api'
import { makePlayer } from '@/test/fixtures/players'
import { renderApp } from '@/test/render'

beforeEach(() => {
  localStorage.clear()
  sessionStorage.clear()
  shortlist.reset()
  compareSelection.reset()
})
afterEach(() => vi.restoreAllMocks())

const a = makePlayer({ player_id: '1', display_name: 'Alpha One' })
const b = makePlayer({ player_id: '2', display_name: 'Bravo Two', position: 'DEF', minutes: { value: 300, state: 'recorded' } })
const c = makePlayer({ player_id: '3', display_name: 'Charlie Three' })

function profiles(): Record<string, ProfileResponse> {
  const pa = makeProfile(a)
  const pb = makeProfile(b)
  // Different values so bars and figures can be told apart; one missing value in Assists.
  pb.season_stats = pb.season_stats.map((s) => s.metric_id === 'goals_scored'
    ? { ...s, total: { value: 2, state: 'recorded' }, per_90: { value: 0.25, state: 'recorded' } }
    : s.metric_id === 'assists' ? { ...s, total: { value: null, state: 'missing' }, per_90: { value: null, state: 'missing' } } : s)
  return { 1: pa, 2: pb, 3: makeProfile(c) }
}

const location = () => screen.getByTestId('location').textContent
const row = (label: string) => screen.getByRole('rowheader', { name: label }).closest('tr')!

describe('compare page', () => {
  it('shows the players side by side with all statistics, per 90 by default', async () => {
    const api = fakeApi([a, b, c], profiles())
    renderApp('/compare?ids=1,2')
    expect(await screen.findByRole('columnheader', { name: /alpha one/i })).toBeInTheDocument()
    expect(api.bodies.at(-1)).toEqual({ player_ids: ['1', '2'] })
    expect(screen.getAllByRole('rowheader')).toHaveLength(26)
    expect(screen.getByRole('button', { name: 'Per 90' })).toHaveAttribute('aria-pressed', 'true')
    expect(within(row('Goals scored')).getAllByRole('cell').map((x) => x.textContent)).toEqual(['0.50Leads', '0.25'])
    expect(screen.getByText('Season 2026/27, to gameweek 2')).toBeInTheDocument()
    expect(document.title).toBe('Compare, PL-Dashboard')
  })

  it('switches to season totals in the URL', async () => {
    fakeApi([a, b], profiles())
    renderApp('/compare?ids=1,2')
    await screen.findByRole('table')
    await userEvent.click(screen.getByRole('button', { name: 'Season total' }))
    expect(location()).toBe('/compare?ids=1,2&view=total')
    expect(within(row('Goals scored')).getAllByRole('cell').map((x) => x.textContent)).toEqual(['1', '2Leads'])
  })

  it('shows minutes as a season total even in the per-90 view', async () => {
    fakeApi([a, b], profiles())
    renderApp('/compare?ids=1,2')
    await screen.findByRole('table')
    expect(within(row('Minutes played (season total)')).getAllByRole('cell').map((x) => x.textContent))
      .toEqual(['1,200 min', '300 min'])
  })

  it('marks the leader of a row in words, with bars only where every value is available', async () => {
    fakeApi([a, b], profiles())
    const { container } = renderApp('/compare?ids=1,2')
    await screen.findByRole('table')
    const goals = row('Goals scored')
    const bars = goals.querySelectorAll('[style*="width"]')
    expect(bars).toHaveLength(2)
    expect((bars[0] as HTMLElement).style.width).toBe('100%')
    expect((bars[1] as HTMLElement).style.width).toBe('50%')
    expect(row('Assists').querySelectorAll('[style*="width"]')).toHaveLength(0)
    expect(within(row('Assists')).getByText(/missing from the data/i)).toBeInTheDocument()
    expect(container.querySelector('table .bg-primary, table .text-primary')).toBeNull()
    expect(screen.getByRole('region', { name: /notes on this comparison/i })).toHaveTextContent('does not rate the players overall')
  })

  it('says who leads on what, by name, and never who is better', async () => {
    fakeApi([a, b], profiles())
    renderApp('/compare?ids=1,2')
    const leads = await screen.findByRole('region', { name: 'Who leads on what' })
    const [one, two] = within(leads).getAllByRole('listitem')
    expect(one).toHaveTextContent('Leads on 1 of 1')
    expect(one).toHaveTextContent('Goals scored')
    expect(two).toHaveTextContent('Leads on 0 of 1')
    expect(leads).not.toHaveTextContent(/better|best|winner/i)
    expect(within(row('Yellow cardsLower leads')).queryByText('Leads')).not.toBeInTheDocument() // a tie
  })

  it('names the players each comparability flag applies to', async () => {
    fakeApi([a, b], profiles())
    renderApp('/compare?ids=1,2')
    const notes = await screen.findByRole('region', { name: /notes on this comparison/i })
    expect(notes).toHaveTextContent('different position groups')
  })

  it('removes and adds players through the URL', async () => {
    fakeApi([a, b, c], profiles())
    renderApp('/compare?ids=1,2')
    await screen.findByRole('table')
    await userEvent.click(screen.getByRole('button', { name: 'Add player' }))
    await userEvent.type(screen.getByRole('searchbox', { name: 'Player name' }), 'charlie')
    await userEvent.click(await screen.findByRole('button', { name: /charlie three/i }))
    expect(location()).toBe('/compare?ids=1,2,3')
    await userEvent.click(await screen.findByRole('button', { name: 'Remove Bravo Two from comparison' }))
    expect(location()).toBe('/compare?ids=1,3')
    await vi.waitFor(() => expect(compareSelection.items().map((x) => x.player_id)).toEqual(['1', '3']))
  })

  it('asks for a second player when only one is given', async () => {
    fakeApi([a], profiles())
    renderApp('/compare?ids=1')
    expect(await screen.findByRole('heading', { name: 'Add at least one more player' })).toBeInTheDocument()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
  })

  it('offers the tray selection when opened without players', async () => {
    fakeApi([a, b], profiles())
    compareSelection.add(a)
    compareSelection.add(b)
    renderApp('/compare')
    await userEvent.click(screen.getByRole('button', { name: 'Compare Alpha One, Bravo Two' }))
    expect(location()).toBe('/compare?ids=1,2')
    expect(await screen.findByRole('table')).toBeInTheDocument()
  })

  it('names unknown players and compares the rest', async () => {
    fakeApi([a, b], profiles())
    renderApp('/compare?ids=1,2,999')
    expect(await screen.findByRole('heading', { name: 'One player was not found' })).toBeInTheDocument()
    expect(screen.getByText(/no player has the id 999/i)).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Remove them and compare the rest' }))
    expect(location()).toBe('/compare?ids=1,2')
    expect(await screen.findByRole('table')).toBeInTheDocument()
  })

  it('treats an encoded comma as part of one ID', async () => {
    fakeApi([a, b], profiles())
    renderApp('/compare?ids=1%2C2')
    expect(await screen.findByRole('heading', { name: 'Add at least one more player' })).toBeInTheDocument()
  })
})

describe('compare URL parsing', () => {
  it('splits on commas, decodes each ID, drops duplicates and caps at four', () => {
    expect(parseCompareIds('?ids=1,2,2,3,4,5')).toEqual(['1', '2', '3', '4'])
    expect(parseCompareIds('?view=total&ids=a%2Cb,c')).toEqual(['a,b', 'c'])
    expect(parseCompareIds('?ids=%E0%A4%A,7')).toEqual(['7'])
    expect(parseCompareIds('')).toEqual([])
  })
})
