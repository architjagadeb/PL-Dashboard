import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { NextResponse, PercentilesResponse, ProfileResponse } from '@/api/types'
import { cardData, cardFileName, cardText } from '@/lib/card'
import { ordinal } from '@/lib/fan'
import { plainSummary } from '@/lib/summary'
import { mode } from '@/state/mode'
import { fakeApi, makePercentiles, makeProfile, makeSquad, META } from '@/test/fixtures/api'
import { makePlayer } from '@/test/fixtures/players'
import { renderApp } from '@/test/render'

beforeEach(() => {
  localStorage.clear()
  sessionStorage.clear()
  mode.reset()
})
afterEach(() => vi.restoreAllMocks())

const star = makePlayer({ player_id: '3', display_name: 'Star Player' })
const young = (id: string, rank: number, close: boolean) => ({
  player: makePlayer({ player_id: id, display_name: `Young ${id}`, age: { value: 19, state: 'recorded' } }),
  overall_rank: rank, close, alike_on: ['Assists', 'Tackles', 'Expected Goals'], differs_on: 'Recoveries', differs_higher: false,
})
const makeNext = (over: Partial<NextResponse> = {}): NextResponse => ({
  meta: { ...META, similarity_configuration_version: 'experimental-b0-v1' }, star, status: 'ok', reason: null,
  age_max: 23, min_minutes: 450, others: 127, young: 2, unknown_age: 0,
  items: [young('8', 3, true), young('9', 61, false)], ...over,
})

/** The usual fake API, plus /next. */
function fakeNext(body: NextResponse, profiles: Record<string, ProfileResponse> = {}, percentiles: Record<string, PercentilesResponse> = {}) {
  const api = fakeApi(makeSquad(8), profiles, {}, { percentiles })
  const serve = api.fetch.getMockImplementation()!
  const asked: string[] = []
  api.fetch.mockImplementation(async (input, init) => {
    if (!/\/next\?/.test(String(input))) return serve(input, init)
    asked.push(String(input))
    return new Response(JSON.stringify(body), { headers: { 'Content-Type': 'application/json' } })
  })
  return asked
}

describe('mode', () => {
  it('is fan on a first visit, and remembers the choice', () => {
    expect(mode.get()).toBe('fan')
    mode.set('scout')
    mode.reset()
    expect(mode.get()).toBe('scout')
    localStorage.setItem('pl-dashboard.mode', '{"version":1,"mode":"other"}')
    mode.reset()
    expect(mode.get()).toBe('fan')
  })

  it('switches what a page shows without changing the address', async () => {
    fakeApi(makeSquad(8))
    renderApp('/players', 'fan')
    await screen.findByRole('table')
    const nav = screen.getByRole('navigation', { name: 'Main' })
    expect(within(nav).getByRole('link', { name: 'Who’s next' })).toBeInTheDocument()
    expect(within(nav).queryByRole('link', { name: 'Shortlist' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /^Shortlist Player/ })).not.toBeInTheDocument()
    await userEvent.click(within(screen.getByRole('group', { name: 'Mode' })).getByRole('button', { name: 'Scout' }))
    expect(within(nav).getByRole('link', { name: 'Shortlist' })).toBeInTheDocument()
    expect(screen.getAllByRole('button', { name: /^Shortlist Player/ }).length).toBeGreaterThan(0)
    expect(screen.getByTestId('location')).toHaveTextContent('/players')
  })
})

describe('who’s next', () => {
  it('separates close matches from the merely nearest', async () => {
    fakeNext(makeNext())
    renderApp('/next?star=3', 'fan')
    expect(await screen.findByRole('heading', { name: 'Closest to Star Player' })).toBeInTheDocument()
    const close = screen.getByRole('region', { name: 'Closest to Star Player' })
    expect(close).toHaveTextContent('3rd closest of 127, at any age')
    expect(close).toHaveTextContent('Most alike on assists, tackles and expected goals. Biggest difference: fewer recoveries.')
    expect(close).not.toHaveTextContent('Young 9')
    expect(screen.getByRole('region', { name: 'Further away' })).toHaveTextContent('Young 9')
    expect(within(close).getByRole('link', { name: 'Compare with Star Player' })).toHaveAttribute('href', '/compare?ids=3,8')
  })

  it('says nobody yet when no young player is close', async () => {
    fakeNext(makeNext({ items: [young('9', 61, false)] }))
    renderApp('/next?star=3', 'fan')
    expect(await screen.findByRole('heading', { name: 'Nobody yet' })).toBeInTheDocument()
    expect(screen.queryByText(/^Closest to/)).not.toBeInTheDocument()
  })

  it('explains an empty answer and a star who cannot be compared', async () => {
    fakeNext(makeNext({ items: [] }))
    const { unmount } = renderApp('/next?star=3', 'fan')
    expect(await screen.findByText(/No 23-or-under midfielders younger than Star Player/)).toBeInTheDocument()
    unmount()
    vi.restoreAllMocks()
    fakeNext(makeNext({ status: 'abstained', reason: 'Star Player has played 90 minutes', items: [] }))
    renderApp('/next?star=3', 'fan')
    expect(await screen.findByText('Star Player has played 90 minutes.')).toBeInTheDocument()
  })

  it('keeps the age in the address', async () => {
    const asked = fakeNext(makeNext())
    renderApp('/next?star=3', 'fan')
    await userEvent.click(await screen.findByRole('button', { name: '21 or under' }))
    expect(screen.getByTestId('location')).toHaveTextContent('/next?star=3&age=21')
    await waitFor(() => expect(asked.at(-1)).toContain('age_max=21'))
  })
})

const withStats = (values: Record<string, number | null>, over = {}) => {
  const p = makeProfile(makePlayer({ display_name: 'Ada', ...over }))
  return { ...p, season_stats: p.season_stats.map((s) => (s.metric_id in values
    ? { ...s, total: { value: values[s.metric_id], state: values[s.metric_id] === null ? 'missing' as const : 'recorded' as const } } : s)) }
}

describe('plain summary', () => {
  it('says goals, pace and finishing', () => {
    const text = plainSummary(withStats({ goals_scored: 6, assists: 2, expected_goals: 3.5, minutes: 1200 }))
    expect(text).toEqual([
      'Ada has 6 goals and 2 assists in 2 appearances. That is a goal or an assist every 150 minutes.',
      'Those chances were worth about 3.5 goals, so that is 2.5 more than expected.',
    ])
  })

  it('never writes a missing figure as zero', () => {
    expect(plainSummary(withStats({ goals_scored: null, minutes: 1200 }))).toEqual([])
    expect(plainSummary(withStats({ minutes: 0 }))).toEqual(['Ada has not played in the league this season.'])
  })

  it('names high and low percentiles, and warns about few minutes', () => {
    const p = makePercentiles(makePlayer())
    const items = [{ ...p.items[0], percentile: 90 }, { ...p.items[1], percentile: 5 }]
    const text = plainSummary(withStats({ goals_scored: 0, assists: 0, expected_goals: 0.2, minutes: 500 }), { ...p, items })
    expect(text).toContain('Minute for minute against other regular midfielders, Ada is among the highest for tackles.')
    expect(text).toContain('Ada is among the lowest for goals.')
    expect(text.at(-1)).toBe('That is from only 500 minutes, so it can change quickly.')
  })
})

describe('player card and overview', () => {
  it('puts named figures on the card, and a dash for a missing one', () => {
    const data = cardData(withStats({ goals_scored: 6, assists: null }), makePercentiles(makePlayer()))
    expect(data.facts.slice(0, 2)).toEqual([{ label: 'Goals', value: '6' }, { label: 'Assists', value: '–' }])
    expect(cardText(data)).toContain('2026/27 to gameweek 2')
    expect(cardFileName('João Félix')).toBe('joao-felix-card.png')
  })

  it('shows the overview to a fan, and every statistic one tap away', async () => {
    const p = makePlayer({ player_id: '3', display_name: 'Star Player' })
    fakeApi([p], { 3: makeProfile(p) }, {}, { percentiles: { 3: makePercentiles(p) } })
    renderApp('/players/3', 'fan')
    expect(await screen.findByRole('heading', { name: 'The season in short' })).toBeInTheDocument()
    expect(screen.getByRole('img', { name: /^Player card\. Star Player/ })).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Percentiles' })).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'See every statistic in scout mode' }))
    expect(await screen.findByRole('link', { name: 'Percentiles' })).toBeInTheDocument()
    expect(screen.queryByRole('heading', { name: 'The season in short' })).not.toBeInTheDocument()
  })

  it('writes ordinals', () => {
    expect([1, 2, 3, 4, 11, 22, 103].map(ordinal)).toEqual(['1st', '2nd', '3rd', '4th', '11th', '22nd', '103rd'])
  })
})
