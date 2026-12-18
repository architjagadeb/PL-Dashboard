import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import gsap from 'gsap'
import { setMotionInTests } from '@/lib/motion'
import { shortlist } from '@/state/shortlist'
import { fakeApi, makeSquad } from '@/test/fixtures/api'
import { renderApp } from '@/test/render'

const location = () => screen.getByTestId('location').textContent

beforeEach(() => {
  localStorage.clear()
  shortlist.reset()
})
afterEach(() => {
  vi.restoreAllMocks()
  setMotionInTests(false)
})

function mockReducedMotion(reduce: boolean) {
  vi.spyOn(window, 'matchMedia').mockImplementation((query: string) => ({
    matches: reduce && query.includes('reduce'), media: query, onchange: null,
    addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {}, dispatchEvent: () => false,
  }) as unknown as MediaQueryList)
}

describe('navbar', () => {
  it('focuses the search with Cmd or Ctrl+K, but not while typing in a field', async () => {
    fakeApi(makeSquad(12))
    renderApp('/players')
    const search = screen.getByRole('combobox', { name: 'Search players' })
    await userEvent.keyboard('{Meta>}k{/Meta}')
    expect(search).toHaveFocus()
    const directory = await screen.findByRole('searchbox', { name: 'Search by name' })
    await userEvent.click(directory)
    await userEvent.keyboard('{Control>}k{/Control}')
    expect(directory).toHaveFocus()
  })

  it('lists matching players as you type; arrows and Enter open one', async () => {
    fakeApi(makeSquad(12))
    renderApp('/')
    await userEvent.type(screen.getByRole('combobox', { name: 'Search players' }), 'Player 01')
    const list = await screen.findByRole('listbox', { name: 'Matching players' })
    expect(await within(list).findByRole('option', { name: /Player 010/ })).toBeInTheDocument()
    expect(within(list).getByRole('option', { name: /All results for/ })).toBeInTheDocument()
    await userEvent.keyboard('{ArrowDown}{Enter}')
    expect(location()).toMatch(/^\/players\/\d+$/)
    expect(screen.queryByRole('listbox')).not.toBeInTheDocument()
  })

  it('closes the list with Escape and keeps Enter as a directory search', async () => {
    fakeApi(makeSquad(12))
    renderApp('/')
    await userEvent.type(screen.getByRole('combobox', { name: 'Search players' }), 'Player')
    await screen.findByRole('listbox')
    await userEvent.keyboard('{Escape}')
    expect(screen.queryByRole('listbox')).not.toBeInTheDocument()
    await userEvent.keyboard('{Enter}')
    expect(location()).toBe('/players?q=Player')
  })

  it('shows the shortlist count and keeps its accessible name', () => {
    fakeApi(makeSquad(4))
    shortlist.add('1')
    shortlist.add('2')
    renderApp('/')
    const nav = screen.getByRole('navigation', { name: 'Main' })
    expect(within(nav).getByRole('link', { name: 'Shortlist, 2 saved' })).toHaveTextContent('Shortlist 2')
  })

  it('keeps the wordmark name in both its long and short forms', () => {
    fakeApi(makeSquad(4))
    renderApp('/players')
    expect(screen.getByRole('link', { name: 'PL-Dashboard home' })).toHaveAttribute('href', '/')
  })

  it('follows the combobox pattern', async () => {
    fakeApi(makeSquad(12))
    renderApp('/')
    const box = screen.getByRole('combobox', { name: 'Search players' })
    expect(box).toHaveAttribute('aria-expanded', 'false')
    expect(box).toHaveAttribute('aria-autocomplete', 'list')
    await userEvent.type(box, 'Player 01')
    const list = await screen.findByRole('listbox', { name: 'Matching players' })
    expect(box).toHaveAttribute('aria-expanded', 'true')
    expect(box).toHaveAttribute('aria-controls', list.id)
    await within(list).findByRole('option', { name: /Player 010/ })
    expect(box).not.toHaveAttribute('aria-activedescendant')
    await userEvent.keyboard('{ArrowDown}')
    const first = within(list).getAllByRole('option')[0]
    expect(box).toHaveAttribute('aria-activedescendant', first.id)
    expect(first).toHaveAttribute('aria-selected', 'true')
    await userEvent.keyboard('{ArrowUp}')
    expect(box).not.toHaveAttribute('aria-activedescendant')
    await userEvent.keyboard('{Escape}')
    expect(box).toHaveAttribute('aria-expanded', 'false')
  })

  it('aborts the request for an older term when typing continues', async () => {
    const api = fakeApi(makeSquad(12))
    const serve = api.fetch.getMockImplementation()!
    const signals: Record<string, AbortSignal | undefined> = {}
    api.fetch.mockImplementation((input, init) => {
      const q = new URL(String(input), 'http://localhost').searchParams.get('q')
      if (q === 'Pl') {
        signals[q] = init?.signal ?? undefined
        return new Promise((_, reject) => init?.signal?.addEventListener('abort', () => reject(new DOMException('Aborted', 'AbortError'))))
      }
      return serve(input, init)
    })
    renderApp('/')
    const box = screen.getByRole('combobox', { name: 'Search players' })
    await userEvent.type(box, 'Pl')
    await vi.waitFor(() => expect(signals.Pl).toBeDefined())
    await userEvent.type(box, 'ayer 01')
    await vi.waitFor(() => expect(signals.Pl?.aborted).toBe(true))
    const list = await screen.findByRole('listbox')
    expect(await within(list).findByRole('option', { name: /Player 010/ })).toBeInTheDocument()
  })

  it('says when search cannot reach the API, and tries again', async () => {
    const api = fakeApi(makeSquad(12))
    const serve = api.fetch.getMockImplementation()!
    let down = true
    api.fetch.mockImplementation((input, init) =>
      down && String(input).includes('/players?') ? Promise.reject(new TypeError('Failed to fetch')) : serve(input, init))
    renderApp('/')
    await userEvent.type(screen.getByRole('combobox', { name: 'Search players' }), 'Player 01')
    expect(await screen.findByRole('alert')).toHaveTextContent('Search unavailable: the local API could not be reached')
    down = false
    await userEvent.click(screen.getByRole('button', { name: 'Try again' }))
    expect(await screen.findByRole('option', { name: /Player 010/ })).toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })

  it('sheet menu: Escape closes it, focus stays inside, and returns to the menu button', async () => {
    fakeApi(makeSquad(4))
    renderApp('/')
    const trigger = screen.getByRole('button', { name: 'Menu' })
    await userEvent.click(trigger)
    const dialog = screen.getByRole('dialog', { name: 'Menu' })
    expect(dialog).toContainElement(document.activeElement as HTMLElement)
    for (let i = 0; i < 8; i++) {
      await userEvent.tab()
      expect(dialog).toContainElement(document.activeElement as HTMLElement)
    }
    await userEvent.tab({ shift: true })
    expect(dialog).toContainElement(document.activeElement as HTMLElement)
    await userEvent.keyboard('{Escape}')
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(trigger).toHaveFocus()
  })

  const bar = () => document.querySelector<HTMLElement>('nav[aria-label="Main"] ul > span[aria-hidden]')!

  it('nav underline slides to the new section when motion is allowed', async () => {
    fakeApi(makeSquad(4))
    setMotionInTests(true)
    mockReducedMotion(false)
    renderApp('/players')
    const to = vi.spyOn(gsap, 'to')
    await userEvent.click(screen.getByRole('link', { name: 'Compare' }))
    expect(to.mock.calls.some(([target]) => target === bar())).toBe(true)
    gsap.killTweensOf(bar())
  })

  it('nav underline jumps without sliding under reduced motion', async () => {
    fakeApi(makeSquad(4))
    setMotionInTests(true)
    mockReducedMotion(true)
    renderApp('/players')
    const to = vi.spyOn(gsap, 'to')
    const set = vi.spyOn(gsap, 'set')
    await userEvent.click(screen.getByRole('link', { name: 'Compare' }))
    expect(to.mock.calls.some(([target]) => target === bar())).toBe(false)
    expect(set.mock.calls.some(([target]) => target === bar())).toBe(true)
    expect(gsap.isTweening(bar())).toBe(false)
    expect(bar().style.visibility).toBe('inherit')
  })
})
