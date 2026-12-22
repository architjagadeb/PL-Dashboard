import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { formatChance } from '@/lib/format'
import { fakeApi, makeForecast, makePercentiles, makeProfile } from '@/test/fixtures/api'
import { makePlayer } from '@/test/fixtures/players'
import { renderApp } from '@/test/render'

afterEach(() => vi.restoreAllMocks())

const player = makePlayer({ player_id: '7', display_name: 'Tester' })
const profiles = { 7: makeProfile(player) }
const STALE = { code: 'insights_stale', message: 'Built from gameweek 1 data 7 days ago.' }

describe('percentiles tab', () => {
  const open = (over = {}) => {
    fakeApi([player], profiles, {}, { percentiles: { 7: makePercentiles(player, over) } })
    renderApp('/players/7/percentiles')
  }

  it('opens from the profile and says who the player is compared with', async () => {
    fakeApi([player], profiles, {}, { percentiles: { 7: makePercentiles(player) } })
    renderApp('/players/7')
    await userEvent.click(await screen.findByRole('link', { name: 'Percentiles' }))
    expect(await screen.findByText(/compared with 11 other midfielders with 900\+ minutes, 2026\/27 to gameweek 2/i)).toBeInTheDocument()
    expect(screen.getByTestId('location')).toHaveTextContent('/players/7/percentiles')
  })

  it('shows each statistic on its own, in the approved words', async () => {
    open()
    const row = (await screen.findByRole('heading', { level: 3, name: 'Tackles' })).closest('li')!
    expect(row).toHaveTextContent('2.50 per 90')
    expect(row).toHaveTextContent('more than 8 of the 11 other midfielders')
    expect(screen.getByText(/percentiles are never combined/i)).toBeInTheDocument()
    expect(screen.getByText('Red cards: fewer than 50% of the pool have any.')).toBeInTheDocument()
  })

  it('draws one line per player in the pool and raises this one and any tied', async () => {
    open()
    const lines = async (name: string) => {
      const row = (await screen.findByRole('heading', { level: 3, name })).closest('li')!
      return [...within(row).getByTestId('pool-lines').children].map((x) => x.firstElementChild!.hasAttribute('data-here'))
    }
    const tackles = await lines('Tackles')
    expect(tackles).toHaveLength(12)
    expect(tackles.flatMap((here, i) => (here ? [i] : []))).toEqual([8])
    expect((await lines('Goals scored')).flatMap((here, i) => (here ? [i] : []))).toEqual([0, 1, 2, 3])
  })

  it.each([
    ['not_in_pool', 'Percentiles compare midfielders with 900+ minutes.', 'No percentiles for this player'],
    ['unavailable', 'These have not been built yet.', 'Percentiles are not available yet'],
  ] as const)('explains %s instead of an empty list', async (status, reason, title) => {
    open({ status, reason, items: [], withheld: [] })
    expect(await screen.findByRole('heading', { level: 2, name: title })).toBeInTheDocument()
    expect(screen.getByText(reason)).toBeInTheDocument()
  })

  it('passes on the out-of-date notice', async () => {
    open({ notices: [STALE] })
    expect(await screen.findByText(STALE.message)).toBeInTheDocument()
  })
})

describe('forecast tab', () => {
  const open = (over = {}) => {
    fakeApi([player], profiles, {}, { forecast: { 7: makeForecast(player, over) } })
    renderApp('/players/7/forecast')
  }

  it('says which gameweeks, from which data, and what is left out', async () => {
    open()
    expect(await screen.findByText(/gameweeks 3 to 5, forecast from data to gameweek 2 \(made 29 Aug 2026\)/i)).toBeInTheDocument()
    expect(screen.getByText(/injury news and suspensions are not included/i)).toBeInTheDocument()
  })

  it('gives the chance of playing per gameweek, never a false certainty', async () => {
    open()
    const card = await screen.findByRole('region', { name: 'Chance of playing' })
    expect(within(card).getAllByRole('definition').map((d) => d.textContent)).toEqual(['93%', 'Over 99%', 'Under 1%'])
  })

  it('explains a flat 0% as a gameweek without a match, only when there is one', async () => {
    open({ plays: [{ gameweek: 3, probability: 0.9 }, { gameweek: 4, probability: 0 }] })
    expect(await screen.findByRole('region', { name: 'Chance of playing' })).toHaveTextContent('0% means the club has no match.')
  })

  it('shows every forecast with its range, or says there is none', async () => {
    open()
    expect(await screen.findByRole('region', { name: 'Minutes' })).toHaveTextContent('210 min80% range: 120 to 270')
    expect(screen.getByRole('region', { name: 'Expected Goals' })).toHaveTextContent('0.21 per 9080% range: 0.05 to 0.48')
    expect(screen.getByRole('region', { name: 'Expected Assists' })).toHaveTextContent('No range: it could not be calibrated.')
  })

  it.each([
    ['not_forecast', 'No longer in the league.', 'No forecast for this player'],
    ['unavailable', 'These have not been built yet.', 'Forecasts are not available yet'],
  ] as const)('explains %s', async (status, reason, title) => {
    open({ status, reason, minutes: null, per_90: [], plays: [], gameweeks: [] })
    expect(await screen.findByRole('heading', { level: 2, name: title })).toBeInTheDocument()
    expect(screen.getByText(reason)).toBeInTheDocument()
  })

  it('offers a retry when the request fails', async () => {
    fakeApi([player], profiles)
    renderApp('/players/7/forecast')
    expect(await screen.findByRole('button', { name: 'Try again' })).toBeInTheDocument()
  })
})

it('formats chances', () => {
  expect([0, 0.004, 0.01, 0.555, 0.99, 0.995, 1].map(formatChance)).toEqual(['0%', 'Under 1%', '1%', '56%', '99%', 'Over 99%', 'Over 99%'])
})
