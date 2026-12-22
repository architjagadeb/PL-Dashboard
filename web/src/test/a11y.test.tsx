import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { compareSelection } from '@/state/compare'
import { shortlist } from '@/state/shortlist'
import { fakeApi, makeAbstained, makeExtended, makeForecast, makePercentiles, makeProfile, makeSimilar, makeSquad } from '@/test/fixtures/api'
import { renderApp } from '@/test/render'

// Structural accessibility checks on every screen, with synthetic data (no axe dependency).
const squad = makeSquad(12)
const profiles = Object.fromEntries(squad.map((p) => [p.player_id, makeProfile(p)]))

beforeEach(() => {
  localStorage.clear()
  sessionStorage.clear()
  shortlist.reset()
  compareSelection.reset()
  fakeApi(squad, profiles, { 1: () => makeSimilar(squad[0], 3), 2: () => makeAbstained(squad[1]) }, {
    extended: { 1: () => makeExtended(squad[0], 3) },
    percentiles: { 1: makePercentiles(squad[0]) }, forecast: { 1: makeForecast(squad[0]) },
  })
})
afterEach(() => vi.restoreAllMocks())

function accessibleName(el: Element): string {
  const labelledBy = el.getAttribute('aria-labelledby')
  if (labelledBy) return labelledBy.split(' ').map((id) => document.getElementById(id)?.textContent ?? '').join(' ').trim()
  const label = el.getAttribute('aria-label') ?? (el as HTMLElement).title
  if (label) return label
  if ((el instanceof HTMLInputElement || el instanceof HTMLButtonElement) && el.labels?.length) return [...el.labels].map((l) => l.textContent).join(' ').trim()
  return el.textContent?.trim() ?? ''
}

function audit() {
  const main = document.getElementById('main')!
  expect(within(main).getAllByRole('heading', { level: 1 })).toHaveLength(1)
  const levels = [...document.querySelectorAll('h1, h2, h3, h4, h5, h6')].map((h) => Number(h.tagName[1]))
  levels.forEach((level, i) => {
    if (i > 0) expect(level, `heading levels ${levels.join(',')}`).toBeLessThanOrEqual(levels[i - 1] + 1)
  })
  for (const el of document.querySelectorAll('a[href], button, [role="button"]')) {
    expect(accessibleName(el), el.outerHTML.slice(0, 120)).not.toBe('')
  }
  for (const el of document.querySelectorAll('input, select, textarea')) {
    expect(accessibleName(el), el.outerHTML.slice(0, 120)).not.toBe('')
  }
  for (const table of document.querySelectorAll('table')) {
    expect(table.querySelector('caption')?.textContent?.trim(), 'table caption').toBeTruthy()
    expect(table.querySelectorAll('th').length).toBeGreaterThan(0)
  }
  const ids = [...document.querySelectorAll('[id]')].map((el) => el.id)
  expect(ids.length).toBe(new Set(ids).size)
}

describe('accessibility structure', () => {
  it.each([
    ['home', '/', /find statistical/i],
    ['leaders', '/leaders?metric=tackles&basis=per90', /^leaders$/i],
    ['directory', '/players', /^players$/i],
    ['directory, sorted and filtered', '/players?sort=tackles&price=9&min=tackles:1', /^players$/i],
    ['profile', '/players/1', /player 001/i],
    ['percentiles', '/players/1/percentiles', /player 001/i],
    ['forecast', '/players/1/forecast', /player 001/i],
    ['similar players', '/players/1/similar?open=100', /player 001/i],
    ['similar players, fewer minutes', '/players/1/similar?fewer=1', /player 001/i],
    ['abstained similar players', '/players/2/similar', /player 002/i],
    ['compare', '/compare?ids=1,2', /^compare$/i],
    ['compare, picking', '/compare', /^compare$/i],
    ['not found', '/nowhere', /page not found/i],
  ])('%s', async (_, path, title) => {
    renderApp(path)
    await screen.findByRole('heading', { level: 1, name: title })
    // Let the page's data arrive before auditing.
    await new Promise((r) => setTimeout(r, 50))
    audit()
  })

  it('shortlist, with saved players', async () => {
    shortlist.add('1')
    shortlist.add('2')
    renderApp('/shortlist')
    await screen.findByRole('table')
    audit()
  })
})

describe('navigation', () => {
  it('moves focus to the main region on a new page, but not on a tab or filter change', async () => {
    renderApp('/players')
    await screen.findByRole('table')
    expect(document.activeElement).not.toBe(document.getElementById('main'))
    await userEvent.click(screen.getByRole('button', { name: 'Midfielders' }))
    expect(document.activeElement).not.toBe(document.getElementById('main'))
    await userEvent.click(screen.getByRole('link', { name: 'Player 003' }))
    await screen.findByRole('heading', { level: 1, name: 'Player 003' })
    expect(document.activeElement).toBe(document.getElementById('main'))
    await userEvent.click(screen.getByRole('link', { name: 'Similar players' }))
    expect(document.activeElement).not.toBe(document.getElementById('main'))
  })

  it('offers the sections in a menu (shown under 60rem)', async () => {
    shortlist.add('1')
    renderApp('/')
    await userEvent.click(screen.getByRole('button', { name: 'Menu' }))
    const menus = screen.getAllByRole('navigation', { name: 'Main' })
    const menu = menus[menus.length - 1]
    expect(within(menu).getAllByRole('link').map((a) => a.textContent)).toEqual(['Leaders', 'Players', 'Compare', 'Map', 'Shortlist 1'])
    await userEvent.click(within(menu).getByRole('link', { name: /compare/i }))
    expect(screen.getByTestId('location')).toHaveTextContent('/compare')
    expect(screen.queryAllByRole('navigation', { name: 'Main' })).toHaveLength(1)
  })

  it('collapses the directory filters behind a Filters button', async () => {
    renderApp('/players?position=MID&club=1')
    await screen.findByRole('table')
    const toggle = screen.getByRole('button', { name: 'Filters, 2' })
    expect(toggle).toHaveAttribute('aria-expanded', 'false')
    expect(document.getElementById('directory-filters')).toHaveClass('max-[60rem]:hidden')
    await userEvent.click(toggle)
    expect(toggle).toHaveAttribute('aria-expanded', 'true')
    expect(document.getElementById('directory-filters')).not.toHaveClass('max-[60rem]:hidden')
  })
})
