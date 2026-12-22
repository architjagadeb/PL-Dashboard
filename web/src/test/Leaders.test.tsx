import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { fakeApi, makeSquad } from '@/test/fixtures/api'
import { renderApp } from '@/test/render'

const location = () => screen.getByTestId('location').textContent
const rows = () => within(screen.getByRole('table')).getAllByRole('row').slice(1)

beforeEach(() => {
  localStorage.clear()
  sessionStorage.clear()
})
afterEach(() => vi.restoreAllMocks())

describe('leaders page', () => {
  it('ranks by goals by default, and says what is ranked', async () => {
    fakeApi(makeSquad(12))
    renderApp('/leaders')
    expect(await screen.findByRole('table', { name: 'Players in order of Goals scored' })).toBeInTheDocument()
    expect(rows()[0]).toHaveTextContent(/^1Player 012/)
    expect(screen.getByText('Goals scored, 2026/27 to gameweek 2. 11 players.')).toBeInTheDocument()
    expect(document.title).toBe('Leaders, PL-Dashboard')
  })

  it('keeps every setting in the URL and sends it', async () => {
    const api = fakeApi(makeSquad(12))
    renderApp('/leaders')
    await screen.findByRole('table')
    await userEvent.selectOptions(screen.getByRole('combobox', { name: 'Statistic' }), 'tackles')
    await userEvent.click(screen.getByRole('button', { name: 'Per 90' }))
    await userEvent.click(screen.getByRole('button', { name: 'Last 5 gameweeks' }))
    await userEvent.click(screen.getByRole('button', { name: 'Lowest first' }))
    await userEvent.click(screen.getByRole('button', { name: 'Defenders' }))
    await userEvent.type(screen.getByRole('spinbutton', { name: 'Minimum minutes' }), '200')
    await vi.waitFor(() => expect(location()).toBe('/leaders?metric=tackles&basis=per90&order=asc&position=DEF&window=5&minutes=200'))
    await vi.waitFor(() => expect(Object.fromEntries(api.calls.at(-1)!.searchParams)).toEqual({
      metric: 'tackles', basis: 'per_90', order: 'asc', position: 'DEF', window: '5', min_minutes: '200', limit: '50',
    }))
  })

  it('has no per-90 view of minutes, and ignores malformed settings', async () => {
    const api = fakeApi(makeSquad(4))
    renderApp('/leaders?metric=minutes&basis=per90&window=7&minutes=lots&position=XYZ')
    await screen.findByRole('table')
    expect(screen.getByRole('button', { name: 'Per 90' })).toBeDisabled()
    expect(Object.fromEntries(api.calls.find((u) => u.pathname.endsWith('/leaders'))!.searchParams)).toEqual({ metric: 'minutes', limit: '50' })
  })

  it('says when nobody can be ranked', async () => {
    fakeApi([])
    renderApp('/leaders?position=GKP')
    expect(await screen.findByRole('heading', { name: 'Nobody to rank' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Any position, any minutes' }))
    expect(location()).toBe('/leaders?metric=goals_scored&minutes=0')
  })
})
