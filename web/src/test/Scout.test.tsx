import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { GameweekItem, GameweeksResponse, TypesResponse } from '@/api/types'
import { playersCsv } from '@/lib/export'
import { rate } from '@/lib/trends'
import { readMap, writeMap } from '@/pages/map/params'
import { shortlist } from '@/state/shortlist'
import { fakeApi, makeProfile, makeSquad, META, NO_TYPES, REFERENCE } from '@/test/fixtures/api'
import { makePlayer } from '@/test/fixtures/players'
import { renderApp } from '@/test/render'

beforeEach(() => {
  localStorage.clear()
  sessionStorage.clear()
  shortlist.reset()
})
afterEach(() => vi.restoreAllMocks())

const played = (gameweek: number, minutes: number | null, tackles: number | null): GameweekItem =>
  ({ gameweek, status: 'played', matches: [{ opponent: 'BET', venue: 'home' }], values: { minutes, tackles } })
const idle = (gameweek: number, status: 'did_not_play' | 'no_match'): GameweekItem => ({ gameweek, status, matches: [], values: {} })

describe('trends', () => {
  it('rates over the minutes played, and never treats missing as zero', () => {
    expect(rate([played(1, 90, 3), idle(2, 'no_match'), played(3, 45, 0)], 'tackles')).toEqual({ value: 2, state: 'recorded' })
    expect(rate([played(1, 90, 3), played(2, 90, null)], 'tackles')).toEqual({ value: null, state: 'missing' })
    expect(rate([idle(1, 'did_not_play')], 'tackles')).toEqual({ value: null, state: 'undefined' })
  })

  it('lists every gameweek, telling unused, absent and missing apart', async () => {
    const p = makePlayer({ player_id: '3' })
    const gameweeks: GameweeksResponse = {
      meta: META, player_id: '3', period: makeProfile(p).period, metrics: REFERENCE.metrics,
      items: [played(1, 90, 4), played(2, 80, null), idle(3, 'did_not_play'), idle(4, 'no_match')],
    }
    fakeApi([p], { 3: makeProfile(p) }, {}, { gameweeks: { 3: gameweeks } })
    renderApp('/players/3/trends?stat=tackles')
    const table = await screen.findByRole('table')
    const rows = within(table).getAllByRole('row').slice(1).map((r) => r.textContent)
    expect(rows[0]).toContain('No match')
    expect(rows[1]).toContain('Did not play')
    expect(rows[2]).toContain('Missing from the data')
    expect(rows[3]).toBe('1BET home904')
    await userEvent.selectOptions(screen.getByLabelText('Statistic'), 'assists')
    expect(screen.getByTestId('location')).toHaveTextContent('stat=assists')
  })
})

describe('player map', () => {
  it('keeps its state in the address, without the defaults', () => {
    expect(writeMap(readMap(new URLSearchParams())).toString()).toBe('position=MID')
    const s = readMap(new URLSearchParams('position=DEF&x=tackles&y=<bad>&minutes=900'))
    expect(s).toMatchObject({ position: 'DEF', x: 'tackles', y: 'expected_assists', minMinutes: 900 })
    expect(readMap(writeMap(s))).toEqual(s)
  })

  it('says why a position has no types, and still lists the players', async () => {
    fakeApi(makeSquad(8))
    renderApp('/map?position=FWD')
    expect(await screen.findByRole('heading', { name: 'No player types for forwards' })).toBeInTheDocument()
    expect(screen.getByText(NO_TYPES.reason!)).toBeInTheDocument()
    await userEvent.click(screen.getByText('All 2 players as a table'))
    expect(screen.getByRole('link', { name: 'Player 008' })).toHaveAttribute('href', '/players/8')
  })

  it('describes types by their numbers, with how firm they are', async () => {
    const stat = (metric_id: string, label: string, difference: number) => ({ metric_id, label, per_90: 1, group_per_90: 1, difference })
    const types: TypesResponse = {
      ...NO_TYPES, status: 'ok', reason: null, pool_size: 128,
      checks: { refit: 0.94, halves: 0.45, halves_players: 124, min_refit: 0.6, min_halves: 0.4 },
      types: [{ id: 'A', players: 68, statistics: [stat('tackles', 'Tackles', -0.6), stat('assists', 'Assists', 0.7), stat('recoveries', 'Recoveries', -0.1)] },
        { id: 'B', players: 60, statistics: [stat('tackles', 'Tackles', 0.2)] }],
      members: { 7: [0.2, 0.8] },
    }
    fakeApi(makeSquad(8), {}, {}, { types })
    renderApp('/map')
    expect(await screen.findByText('More assists. Fewer tackles.')).toBeInTheDocument()
    expect(screen.getByText('Close to the average on every statistic.')).toBeInTheDocument()
    expect(screen.getByText(/0\.94 when a fifth .* 0\.45 between odd and even gameweeks/)).toBeInTheDocument()
    await userEvent.click(screen.getByText(/players as a table/))
    expect(screen.getByRole('cell', { name: 'B, 80%' })).toBeInTheDocument()
  })
})

describe('shortlist export', () => {
  it('writes totals and per 90, leaves missing empty and disarms formulas', () => {
    const p = makeProfile(makePlayer({ display_name: '=SUM(1), "x"', age: { value: null, state: 'missing' } }))
    const [header, row] = playersCsv([p]).replace('\uFEFF', '').split('\r\n')
    expect(header).toContain('Tackles,Tackles per 90')
    expect(row.startsWith('"\'=SUM(1), ""x""",Test,Player,Alpha Town,Midfielder,,5.5,12.3,2026/27,2,2,1200,')).toBe(true)
  })

  it('saves in shortlist order, and says when it could not', async () => {
    const [a, b] = makeSquad(2)
    shortlist.add('2')
    shortlist.add('1')
    let saved: Blob | undefined
    URL.createObjectURL = vi.fn((x: Blob) => { saved = x; return 'blob:x' })
    URL.revokeObjectURL = vi.fn()
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => {})
    const { unmount } = (fakeApi([a, b], { 1: makeProfile(a), 2: makeProfile(b) }), renderApp('/shortlist'))
    await screen.findByRole('table')
    await userEvent.click(screen.getByRole('button', { name: 'Export CSV' }))
    await vi.waitFor(() => expect(click).toHaveBeenCalledOnce())
    const text = await new Promise<string>((done) => { const r = new FileReader(); r.onload = () => done(String(r.result)); r.readAsText(saved!) })
    expect(text.split('\r\n').slice(1, 3).map((l) => l.split(',')[0])).toEqual(['Player 002', 'Player 001'])
    unmount()
    vi.restoreAllMocks()
    fakeApi([a, b], { 1: makeProfile(a) })
    renderApp('/shortlist')
    await screen.findByRole('table')
    await userEvent.click(screen.getByRole('button', { name: 'Export CSV' }))
    expect(await screen.findByText('The export failed. Try again.')).toBeInTheDocument()
  })
})
