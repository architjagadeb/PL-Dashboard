import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { compareSelection } from '@/state/compare'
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

const player = makePlayer({ player_id: '7', display_name: 'Tester', first_name: 'Terry', last_name: 'Tester' })

describe('player profile', () => {
  it('shows who the player is and the season the figures cover', async () => {
    fakeApi([player], { 7: makeProfile(player) })
    renderApp('/players/7')
    expect(await screen.findByRole('heading', { level: 1, name: 'Tester' })).toBeInTheDocument()
    expect(screen.getByText('Terry Tester')).toBeInTheDocument()
    const facts = screen.getByText('Club').closest('dl')!
    expect(facts).toHaveTextContent('ClubAlpha Town')
    expect(facts).toHaveTextContent('PositionMidfielder')
    expect(facts).toHaveTextContent('Minutes1,200')
    expect(facts).toHaveTextContent('Appearances2')
    expect(facts).toHaveTextContent('Season2026/27, to gameweek 2')
    expect(document.title).toBe('Tester, PL-Dashboard')
  })

  it('shows all 26 statistics in labelled groups, with totals and per 90', async () => {
    fakeApi([player], { 7: makeProfile(player) })
    renderApp('/players/7')
    await screen.findByRole('heading', { level: 1 })
    const headings = within(screen.getByRole('main')).getAllByRole('heading', { level: 2 }).map((h) => h.textContent)
    expect(headings).toEqual(['Playing time', 'Attacking', 'Defending', 'Goalkeeping', 'Discipline', 'FPL scoring indices'])
    expect(screen.getAllByRole('rowheader')).toHaveLength(26)

    const xg = screen.getByRole('rowheader', { name: 'Expected Goals' }).closest('tr')!
    expect(within(xg).getAllByRole('cell').map((c) => c.textContent)).toEqual(['1.23', '0.50'])
    const influence = screen.getByRole('rowheader', { name: 'Influence' }).closest('tr')!
    expect(within(influence).getAllByRole('cell')[0]).toHaveTextContent('45.6')
    expect(screen.getByText(/not counts of match events/i)).toBeInTheDocument()
  })

  it('says per 90 does not apply to minutes, rather than inventing a figure', async () => {
    fakeApi([player], { 7: makeProfile(player) })
    renderApp('/players/7')
    const minutes = (await screen.findByRole('rowheader', { name: 'Minutes played' })).closest('tr')!
    const [total, per90] = within(minutes).getAllByRole('cell')
    expect(total).toHaveTextContent('1,200 min')
    expect(per90).toHaveTextContent('Not applicable')
    expect(per90).not.toHaveTextContent(/\d/)
  })

  it('shows missing and not-recorded values as such, never as zero', async () => {
    const profile = makeProfile(player)
    profile.season_stats[1] = { ...profile.season_stats[1], total: { value: null, state: 'missing' }, per_90: { value: null, state: 'missing' } }
    profile.season_stats[2] = { ...profile.season_stats[2], total: { value: null, state: 'not_recorded' }, per_90: { value: null, state: 'not_recorded' } }
    fakeApi([player], { 7: profile })
    renderApp('/players/7')
    const goals = (await screen.findByRole('rowheader', { name: 'Goals scored' })).closest('tr')!
    expect(within(goals).getAllByText(/missing from the data/i)).toHaveLength(2)
    const assists = screen.getByRole('rowheader', { name: 'Assists' }).closest('tr')!
    expect(within(assists).getAllByText(/not recorded by the data provider/i)).toHaveLength(2)
    expect(within(assists).queryByText('0')).not.toBeInTheDocument()
  })

  it('shows the API notices and flags low minutes and players no longer listed', async () => {
    const low = makePlayer({ ...player, minutes: { value: 300, state: 'recorded' }, lifecycle_status: 'inactive' })
    fakeApi([low], { 7: makeProfile(low, { notices: [
      { code: 'low_minutes', message: 'Per-90 values are based on 300 minutes.' },
      { code: 'inactive_player', message: 'This player is no longer listed in the league data.' },
    ] }) })
    renderApp('/players/7')
    await screen.findByRole('heading', { level: 1 })
    const notes = screen.getByRole('region', { name: /notes on this data/i })
    expect(notes).toHaveTextContent('Per-90 values are based on 300 minutes.')
    expect(notes).toHaveTextContent('no longer listed in the league data')
    expect(screen.getByText('Under 900 minutes')).toBeInTheDocument()
    expect(screen.getByText('No longer listed')).toBeInTheDocument()
  })

  it('places unknown statistics under Other instead of dropping them', async () => {
    const profile = makeProfile(player)
    profile.season_stats.push({ metric_id: 'new_metric', label: 'New metric', unit: 'count', total: { value: 3, state: 'recorded' }, per_90: { value: 0.2, state: 'recorded' } })
    fakeApi([player], { 7: profile })
    renderApp('/players/7')
    expect(await screen.findByRole('heading', { level: 2, name: 'Other' })).toBeInTheDocument()
    expect(screen.getByRole('rowheader', { name: 'New metric' })).toBeInTheDocument()
  })

  it('has URL tabs for statistics and similar players', async () => {
    fakeApi([player], { 7: makeProfile(player) })
    renderApp('/players/7')
    const tabs = await screen.findByRole('navigation', { name: 'Player sections' })
    expect(within(tabs).getByRole('link', { name: 'Season statistics' })).toHaveAttribute('aria-current', 'page')
    await userEvent.click(within(tabs).getByRole('link', { name: 'Similar players' }))
    expect(screen.getByTestId('location')).toHaveTextContent('/players/7/similar')
    expect(within(tabs).getByRole('link', { name: 'Similar players' })).toHaveAttribute('aria-current', 'page')
    expect(screen.getByRole('heading', { level: 1, name: 'Tester' })).toBeInTheDocument()
  })

  it('adds the player to the comparison and the shortlist from the header', async () => {
    fakeApi([player], { 7: makeProfile(player) })
    renderApp('/players/7')
    await userEvent.click(await screen.findByRole('button', { name: 'Compare Tester' }))
    await userEvent.click(screen.getByRole('button', { name: 'Shortlist Tester' }))
    expect(compareSelection.items().map((x) => x.player_id)).toEqual(['7'])
    expect(shortlist.entries().map((e) => e.player_id)).toEqual(['7'])
  })

  it('says when a player does not exist, with a way back', async () => {
    fakeApi([])
    renderApp('/players/999')
    expect(await screen.findByRole('alert')).toHaveTextContent('Player not foundNo player with ID 999.')
    expect(screen.getByRole('link', { name: 'Back to the player list' })).toHaveAttribute('href', '/players')
  })

  it('opens a profile from the directory', async () => {
    fakeApi([player], { 7: makeProfile(player) })
    renderApp('/players')
    await userEvent.click(await screen.findByRole('link', { name: 'Tester' }))
    expect(await screen.findByRole('heading', { level: 1, name: 'Tester' })).toBeInTheDocument()
  })
})

describe('player profile as cards', () => {
  it('puts the player’s facts in the header card, the main four as large chips', async () => {
    fakeApi([player], { 7: makeProfile(player) })
    renderApp('/players/7')
    const header = (await screen.findByRole('heading', { level: 1, name: 'Tester' })).closest('header')!
    const chips = within(header).getAllByRole('definition').map((dd) => [dd.previousElementSibling?.textContent, dd.className.includes('text-2xl')])
    expect(chips).toEqual([['Club', true], ['Minutes', true], ['Appearances', true], ['Owned by', true],
      ['Position', false], ['Age', false], ['Fantasy price', false], ['Season', false]])
    expect(header).toHaveTextContent('£5.5m')
    expect(header).toHaveTextContent('12.3%')
  })

  it('shows each group as a card with its own labelled table, real zeros as 0', async () => {
    const profile = makeProfile(player)
    const i = profile.season_stats.findIndex((x) => x.metric_id === 'goals_scored')
    profile.season_stats[i] = { ...profile.season_stats[i], total: { value: 0, state: 'recorded' }, per_90: { value: 0, state: 'recorded' } }
    fakeApi([player], { 7: profile })
    renderApp('/players/7')
    const card = await screen.findByRole('region', { name: 'Attacking' })
    expect(within(card).getByRole('table', { name: /attacking: season total and per 90/i })).toBeInTheDocument()
    const goals = within(card).getByRole('rowheader', { name: 'Goals scored' }).closest('tr')!
    expect(within(goals).getAllByRole('cell').map((c) => c.textContent)).toEqual(['0', '0.00'])
    expect(goals.querySelector('[data-mark="no-value"]')).toBeNull()
  })

  it('keeps the tabs and both actions together in the sticky bar', async () => {
    fakeApi([player], { 7: makeProfile(player) })
    renderApp('/players/7')
    const tabs = await screen.findByRole('navigation', { name: 'Player sections' })
    const bar = tabs.parentElement!
    expect(bar.className).toContain('sticky')
    expect(within(bar).getByRole('link', { name: 'Similar players' })).toHaveAttribute('href', '/players/7/similar')
    await userEvent.click(within(bar).getByRole('button', { name: 'Compare Tester' }))
    expect(within(bar).getByRole('button', { name: 'Compare Tester' })).toHaveAttribute('aria-pressed', 'true')
    await userEvent.click(within(bar).getByRole('button', { name: 'Shortlist Tester' }))
    expect(within(bar).getByRole('button', { name: 'Shortlist Tester' })).toHaveAttribute('aria-pressed', 'true')
  })

  it('puts the API notices in one callout under the header', async () => {
    fakeApi([player], { 7: makeProfile(player, { notices: [
      { code: 'low_minutes', message: 'Per-90 values are based on 300 minutes.' },
      { code: 'percentiles_not_available', message: 'Position-relative percentiles are not available yet.' },
    ] }) })
    renderApp('/players/7')
    const notes = await screen.findByRole('region', { name: /notes on this data/i })
    expect(notes).toHaveTextContent('Per-90 values are based on 300 minutes.')
    // Percentiles have their own tab, so the old notice is left out.
    expect(notes).not.toHaveTextContent('percentiles are not available')
    expect(notes.className).toContain('bg-muted')
  })
})
