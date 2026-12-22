import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import gsap from 'gsap'
import { setMotionInTests } from '@/lib/motion'
import { compareSelection } from '@/state/compare'
import { shortlist } from '@/state/shortlist'
import { fakeApi, makeAbstained, makeExtended, makeProfile, makeSimilar, SIMILAR_OPTIONS } from '@/test/fixtures/api'
import { makePlayer } from '@/test/fixtures/players'
import { renderApp } from '@/test/render'

beforeEach(() => {
  localStorage.clear()
  sessionStorage.clear()
  shortlist.reset()
  compareSelection.reset()
})
afterEach(() => vi.restoreAllMocks())

const query = makePlayer({ player_id: '7', display_name: 'Tester' })
const location = () => screen.getByTestId('location').textContent
const ledger = () => screen.getByRole('list', { name: /most similar to tester/i })

function setup(make: (limit: number | null) => ReturnType<typeof makeSimilar>, path = '/players/7/similar') {
  const api = fakeApi([query], { 7: makeProfile(query) }, { 7: make })
  renderApp(path)
  return api
}

describe('similar players (match ledger)', () => {
  it('lists candidates closest first, with distance and the pool described in words', async () => {
    setup(() => makeSimilar(query, 5))
    const rows = within(await screen.findByRole('list', { name: /most similar to tester/i })).getAllByRole('listitem')
    expect(rows).toHaveLength(5)
    expect(rows[0]).toHaveTextContent('Rank 1')
    expect(rows[0]).toHaveTextContent('Distance 0.50')
    expect(rows[4]).toHaveTextContent('Distance 1.50')
    expect(screen.getByText(/compared with/i)).toHaveTextContent(
      'Compared with 54 other midfielders with at least 900 minutes, on per-90 values of 2 statistics.')
    expect(screen.getByText('Experimental configuration')).toBeInTheDocument()
    expect(screen.getByText('Normal confidence')).toBeInTheDocument()
    expect(screen.getByText('Distance, lower is closer')).toBeInTheDocument()
  })

  it('keeps the limits next to the results', async () => {
    setup(() => makeSimilar(query, 3))
    const about = await screen.findByRole('region', { name: 'About these results' })
    expect(about).toHaveTextContent('statistical resemblance')
    expect(about).toHaveTextContent('no positional or tactical role information')
    expect(about).toHaveTextContent('lower means more similar')
  })

  it('lists every reason when confidence is low', async () => {
    setup(() => makeSimilar(query, 5, { confidence: { category: 'low', reasons: [
      'small pool: the list covers 5 of only 12 eligible players',
      'FWD similarity is unproven',
    ] } }))
    expect(await screen.findByText('Low confidence')).toBeInTheDocument()
    expect(screen.getByText('Small pool: the list covers 5 of only 12 eligible players.')).toBeInTheDocument()
    expect(screen.getByText('FWD similarity is unproven.')).toBeInTheDocument()
  })

  it('expands a row to show why the player is listed, and keeps it in the URL', async () => {
    setup(() => makeSimilar(query, 3))
    await screen.findByRole('list', { name: /most similar/i })
    const toggle = screen.getByRole('button', { name: 'Show why Match 2 is listed' })
    expect(toggle).toHaveAttribute('aria-expanded', 'false')
    await userEvent.click(toggle)
    expect(location()).toBe('/players/7/similar?open=101')
    const row = within(ledger()).getAllByRole('listitem')[1]
    expect(within(row).getByText('Matches on')).toBeInTheDocument()
    expect(row).toHaveTextContent('Tackles per 90: 1.00 vs 1.05 (almost identical)')
    expect(row).toHaveTextContent('candidate higher; 60% of the difference')
    const share = within(row).getByRole('rowheader', { name: 'Recoveries' }).closest('tr')!
    expect(within(share).getAllByRole('cell').map((c) => c.textContent)).toEqual(['4.00', '6.00', '60%'])
    expect(within(row).getByRole('link', { name: 'Compare with Tester' })).toHaveAttribute('href', '/compare?ids=7,101')
    await userEvent.click(screen.getByRole('button', { name: 'Hide why Match 2 is listed' }))
    expect(location()).toBe('/players/7/similar')
  })

  it('says when there is nothing notable to report', async () => {
    setup(() => makeSimilar(query, 2), '/players/7/similar?open=100')
    const row = within(await screen.findByRole('list', { name: /most similar/i })).getAllByRole('listitem')[0]
    expect(row).toHaveTextContent('No notable differences.')
  })

  it('shows more results on request, up to the API limit', async () => {
    const api = setup((limit) => makeSimilar(query, limit ?? 5))
    await screen.findByRole('list', { name: /most similar/i })
    await userEvent.click(screen.getByRole('button', { name: 'Show more' }))
    expect(location()).toBe('/players/7/similar?limit=15')
    await vi.waitFor(() => expect(within(ledger()).getAllByRole('listitem')).toHaveLength(15))
    expect(api.calls.some((u) => u.pathname.endsWith('/similar') && u.searchParams.get('limit') === '15')).toBe(true)
  })

  it('hides Show more when the list is complete', async () => {
    setup(() => makeSimilar(query, 3), '/players/7/similar?limit=10')
    await screen.findByRole('list', { name: /most similar/i })
    expect(screen.queryByRole('button', { name: 'Show more' })).not.toBeInTheDocument()
  })

  it('flags candidates under the validated minutes and players no longer listed', async () => {
    const list = makeSimilar(query, 2)
    list.results[1] = { ...list.results[1], below_validated_minutes: true,
      player: { ...list.results[1].player, lifecycle_status: 'inactive' } }
    setup(() => list)
    const row = within(await screen.findByRole('list', { name: /most similar/i })).getAllByRole('listitem')[1]
    expect(row).toHaveTextContent('Under validated minutes')
    expect(row).toHaveTextContent('No longer listed')
  })

  it('explains an abstention in words and offers the next steps', async () => {
    setup(() => makeAbstained(query))
    expect(await screen.findByRole('heading', { name: 'No similar players are listed for Tester' })).toBeInTheDocument()
    expect(screen.getByText(/below the 900-minute threshold in use/)).toBeInTheDocument()
    expect(screen.queryByRole('list', { name: /most similar/i })).not.toBeInTheDocument()
    expect(screen.queryByText(/confidence$/i)).not.toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Compare manually' }))
    expect(compareSelection.items().map((x) => x.player_id)).toEqual(['7'])
    expect(location()).toBe('/players?position=MID')
  })

  it('shows an error with a retry when the similarity request fails', async () => {
    fakeApi([query], { 7: makeProfile(query) }) // no similar list: the fake returns 404 problem details
    renderApp('/players/7/similar')
    expect(await screen.findByRole('alert')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /try again/i })).toBeInTheDocument()
  })
})

describe('include players with fewer minutes', () => {
  const name = 'Include players with fewer minutes'
  const open = (path = '/players/7/similar', insights = {}, make = () => makeSimilar(query, 3), who = query) => {
    const api = fakeApi([who], { 7: makeProfile(who) }, { 7: make }, { extended: { 7: () => makeExtended(who, 5) }, ...insights })
    renderApp(path)
    return api
  }
  const asked = (api: ReturnType<typeof open>, end: string) => api.calls.filter((u) => u.pathname.endsWith(end)).length

  it('is off by default and asks only for the validated list', async () => {
    const api = open()
    const toggle = await screen.findByRole('switch', { name })
    expect(toggle).not.toBeChecked()
    expect(toggle).toHaveAccessibleDescription(SIMILAR_OPTIONS.description)
    await screen.findByRole('list', { name: /most similar/i })
    expect(asked(api, '/similar/extended')).toBe(0)
  })

  it('turning it on lists the larger pool as low confidence, and off restores the default', async () => {
    const api = open('/players/7/similar?open=100')
    await userEvent.click(await screen.findByRole('switch', { name }))
    expect(location()).toBe('/players/7/similar?fewer=1')
    expect(await screen.findByText('Low confidence')).toBeInTheDocument()
    expect(screen.getByText(/compared with/i)).toHaveTextContent('80 other midfielders with at least 450 minutes')
    expect(screen.getByText('Minimum minutes set to 450: only 900+ was validated.')).toBeInTheDocument()
    expect(asked(api, '/similar/extended')).toBe(1)
    expect(screen.getByRole('switch', { name })).toHaveFocus()

    await userEvent.click(screen.getByRole('switch', { name }))
    expect(location()).toBe('/players/7/similar')
    expect(await screen.findByText('Normal confidence')).toBeInTheDocument()
    expect(within(ledger()).getAllByRole('listitem')).toHaveLength(3)
  })

  it('opens from a link, without asking for the default list, and resets when the tab is reopened', async () => {
    const api = open('/players/7/similar?fewer=1')
    expect(await screen.findByRole('switch', { name })).toBeChecked()
    await screen.findByText('Low confidence')
    expect(asked(api, '/similar')).toBe(0)
    await userEvent.click(screen.getByRole('link', { name: 'Season statistics' }))
    await userEvent.click(screen.getByRole('link', { name: 'Similar players' }))
    expect(await screen.findByRole('switch', { name })).not.toBeChecked()
  })

  it('is hidden, and ignored in the URL, once it would change nothing', async () => {
    open('/players/7/similar?fewer=1', { options: { ...SIMILAR_OPTIONS, available: false } })
    expect(await screen.findByText('Normal confidence')).toBeInTheDocument()
    expect(screen.queryByRole('switch')).not.toBeInTheDocument()
  })

  it.each([[600, true], [300, false]])('points a player with %i minutes to the switch: %s', async (minutes, helps) => {
    const who = makePlayer({ ...query, minutes: { value: minutes, state: 'recorded' } })
    open('/players/7/similar', {}, () => makeAbstained(who), who)
    await screen.findByRole('heading', { name: /no similar players are listed/i })
    await screen.findByRole('switch', { name })
    expect(screen.queryByText(/turn on .include players with fewer minutes/i) !== null).toBe(helps)
  })
})

function mockReducedMotion(reduce: boolean) {
  vi.spyOn(window, 'matchMedia').mockImplementation((q: string) => ({
    matches: reduce && q.includes('reduce'), media: q, onchange: null,
    addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {}, dispatchEvent: () => false,
  }) as unknown as MediaQueryList)
}

describe('similar players ledger, redesigned', () => {
  afterEach(() => setMotionInTests(false))

  it('shows club and position as chips and a grey distance bar, never lime', async () => {
    setup(() => makeSimilar(query, 3))
    const row = within(await screen.findByRole('list', { name: /most similar/i })).getAllByRole('listitem')[0]
    const player = within(row).getAllByRole('link')[0]
    expect(row).toHaveTextContent(/Rank 1/)
    expect(player.className).toContain('text-lg')
    const bar = row.querySelector<HTMLElement>('[style*="width"]')!
    expect(bar.className).toContain('bg-bar')
    expect(row.innerHTML).not.toMatch(/bg-primary|text-primary/)
  })

  it('slides the panel open with transform and opacity only', async () => {
    setMotionInTests(true)
    mockReducedMotion(false)
    setup(() => makeSimilar(query, 3))
    await screen.findByRole('list', { name: /most similar/i })
    gsap.globalTimeline.getChildren().forEach((t) => t.progress(1)) // finish the rows' stagger in
    await userEvent.click(screen.getByRole('button', { name: 'Show why Match 2 is listed' }))
    const panel = document.getElementById(screen.getByRole('button', { name: 'Hide why Match 2 is listed' }).getAttribute('aria-controls')!)!
    const props = (panel.getAttribute('style') ?? '').split(';').map((d) => d.split(':')[0].trim()).filter(Boolean)
    expect(props.length).toBeGreaterThan(0)
    expect(props.every((p) => ['opacity', 'visibility', 'transform', 'translate', 'rotate', 'scale'].includes(p))).toBe(true)
    gsap.globalTimeline.clear()
  })

  it('opens the panel at once under reduced motion', async () => {
    setMotionInTests(true)
    mockReducedMotion(true)
    setup(() => makeSimilar(query, 3))
    await screen.findByRole('list', { name: /most similar/i })
    await userEvent.click(screen.getByRole('button', { name: 'Show why Match 2 is listed' }))
    const panel = document.getElementById(screen.getByRole('button', { name: 'Hide why Match 2 is listed' }).getAttribute('aria-controls')!)!
    expect(panel.getAttribute('style')).toBeNull()
    expect(within(panel).getByRole('link', { name: 'Compare with Tester' })).toHaveAttribute('data-variant', 'default')
  })
})
