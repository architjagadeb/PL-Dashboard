import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter, useLocation } from 'react-router'
import App from '@/App'
import { mode } from '@/state/mode'
import { fakeApi } from '@/test/fixtures/api'

// Synthetic reference data only (no real player or club data in tests).
const REFERENCE = {
  meta: { dataset_version: '1', data_as_of: '2026-08-29T06:00:12Z', latest_final_gameweek: 2, metric_definitions_version: 'x' },
  clubs: [{ club_id: '1', name: 'Alpha', short_name: 'ALP' }],
  positions: [{ code: 'MID', label: 'Midfielder' }],
  metrics: [],
}

function Location() {
  const location = useLocation()
  return <output data-testid="location">{location.pathname + location.search}</output>
}

function renderAt(path: string) {
  mode.set('scout')
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <App />
        <Location />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

function mockReference(ok = true) {
  if (!ok) return vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('Failed to fetch'))
  const api = fakeApi([])
  const serve = api.fetch.getMockImplementation()!
  api.fetch.mockImplementation(async (input, init) => String(input).startsWith('/api/v1/leaders') ? serve(input, init)
    : String(input).startsWith('/api/v1/reference')
      ? new Response(JSON.stringify(REFERENCE), { status: 200, headers: { 'Content-Type': 'application/json' } })
      : new Response(JSON.stringify({ meta: REFERENCE.meta, total: 0, excluded_missing_count: 0, items: [], empty_reason: null }), { status: 200 }))
  return api.fetch
}

function mockReducedMotion(reduce: boolean) {
  vi.spyOn(window, 'matchMedia').mockImplementation((query: string) => ({
    matches: reduce && query.includes('reduce'), media: query, onchange: null,
    addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {}, dispatchEvent: () => false,
  }) as unknown as MediaQueryList)
}

beforeEach(() => mockReference())
afterEach(() => vi.restoreAllMocks())

describe('app shell', () => {
  it('shows the home page with search, position links and the local-use note', () => {
    renderAt('/')
    expect(screen.getByRole('heading', { level: 1, name: /find statistical/i })).toBeInTheDocument()
    const browse = screen.getByRole('navigation', { name: /browse by position/i })
    expect(within(browse).getByRole('link', { name: 'Midfielders' })).toHaveAttribute('href', '/players?position=MID')
    expect(screen.getByRole('button', { name: 'Search' })).toBeInTheDocument()
    expect(screen.getByText(/one statistic at a time, never overall quality/i)).toBeInTheDocument()
  })

  it('shows which data the screens use, from the API meta', async () => {
    renderAt('/')
    expect(await screen.findByText('Data to gameweek 2, updated 29 Aug 2026')).toBeInTheDocument()
  })

  it('says when the API cannot be reached', async () => {
    vi.restoreAllMocks()
    mockReference(false)
    renderAt('/')
    expect(await screen.findByText(/data status unavailable/i)).toBeInTheDocument()
  })

  it('routes each screen and marks the current section', () => {
    renderAt('/compare')
    expect(screen.getByRole('heading', { name: 'Compare' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Compare' })).toHaveAttribute('aria-current', 'page')
  })

  it('sends the header search to the directory', async () => {
    renderAt('/')
    await userEvent.type(screen.getByRole('combobox', { name: /search players/i }), '  rice {Enter}')
    expect(screen.getByTestId('location')).toHaveTextContent('/players?q=rice')
  })

  it('sends the home search to the directory', async () => {
    renderAt('/')
    await userEvent.type(screen.getByRole('searchbox', { name: /player name/i }), 'saka')
    await userEvent.click(screen.getByRole('button', { name: 'Search' }))
    expect(screen.getByTestId('location')).toHaveTextContent('/players?q=saka')
  })

  it('focuses the header search with the / key, but not while typing elsewhere', async () => {
    renderAt('/')
    const header = screen.getByRole('combobox', { name: /search players/i })
    await userEvent.keyboard('/')
    expect(header).toHaveFocus()
    const home = screen.getByRole('searchbox', { name: /player name/i })
    await userEvent.click(home)
    await userEvent.keyboard('/')
    expect(home).toHaveFocus()
    expect(home).toHaveValue('/')
  })

  it('has a skip link to the main content', () => {
    renderAt('/')
    expect(screen.getByRole('link', { name: 'Skip to content' })).toHaveAttribute('href', '#main')
    expect(document.getElementById('main')).not.toBeNull()
  })

  it('keeps the home heading still under reduced motion', () => {
    mockReducedMotion(true)
    renderAt('/')
    expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Find statistical alternatives')
  })

  it('shows a not-found page for unknown paths', () => {
    renderAt('/nowhere')
    expect(screen.getByRole('heading', { name: /page not found/i })).toBeInTheDocument()
  })
})
