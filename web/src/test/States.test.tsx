import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ApiError } from '@/api/client'
import { EmptyState, ErrorState, LoadingProfile } from '@/components/scout/states'
import { shortlist } from '@/state/shortlist'
import { fakeApi, makeSquad } from '@/test/fixtures/api'
import { renderApp } from '@/test/render'

beforeEach(() => {
  localStorage.clear()
  shortlist.reset()
})
afterEach(() => vi.restoreAllMocks())

describe('shared states', () => {
  it('gives an empty state a title at the level asked for, one line and a primary action', () => {
    render(<EmptyState as="h3" title="Nothing here" action={<button data-variant="default">Fill it</button>}>One line.</EmptyState>)
    expect(screen.getByRole('heading', { level: 3, name: 'Nothing here' })).toBeInTheDocument()
    expect(screen.getByText('One line.')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Fill it' })).toBeInTheDocument()
  })

  it('draws no figure where the browser cannot (no IntersectionObserver in the test DOM)', () => {
    const { container } = render(<EmptyState figure="drawer" title="Nothing saved" />)
    expect(container.querySelector('.empty-figure')).toBeNull()
  })

  it('makes Try again the primary action of an error', async () => {
    const retry = vi.fn()
    render(<ErrorState error={new ApiError(0, null, 'unreachable')} onRetry={retry} />)
    const button = within(screen.getByRole('alert')).getByRole('button', { name: 'Try again' })
    expect(button).toHaveAttribute('data-variant', 'default')
    await userEvent.click(button)
    expect(retry).toHaveBeenCalledOnce()
  })

  it('announces the profile skeleton once, with its label', () => {
    render(<LoadingProfile label="Loading player" />)
    expect(screen.getByRole('status')).toHaveTextContent(/^Loading player$/)
  })
})

describe('states on the pages', () => {
  it('shows the empty shortlist with Browse players as the primary action', async () => {
    fakeApi(makeSquad(4))
    renderApp('/shortlist')
    await screen.findByRole('heading', { name: 'No players saved yet' })
    expect(screen.getByRole('link', { name: 'Browse players' })).toHaveAttribute('data-variant', 'default')
  })

  it('lets the landing page retry saved players when the lookup fails', async () => {
    const api = fakeApi(makeSquad(4))
    const serve = api.fetch.getMockImplementation()!
    let fail = true
    api.fetch.mockImplementation((input, init) =>
      String(input).includes('/lookup/players') && fail ? Promise.reject(new TypeError('Failed to fetch')) : serve(input, init))
    shortlist.add('1')
    renderApp('/')
    const section = await screen.findByRole('region', { name: 'Shortlist' })
    const alert = await within(section).findByRole('alert', {}, { timeout: 3000 })
    expect(within(alert).getByRole('heading', { level: 3, name: 'The local API is not running' })).toBeInTheDocument()
    fail = false
    await userEvent.click(within(alert).getByRole('button', { name: 'Try again' }))
    expect(await within(section).findByRole('link', { name: 'Player 001' })).toBeInTheDocument()
  })

  it('gives the unknown page one h1 and a way back', async () => {
    fakeApi(makeSquad(4))
    renderApp('/no-such-page')
    expect(await screen.findByRole('heading', { level: 1, name: 'Page not found' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Back to search' })).toHaveAttribute('href', '/')
  })
})

describe('the directory past its last page', () => {
  it('offers the first page and shows no impossible range', async () => {
    fakeApi(makeSquad(4))
    renderApp('/players?page=99')
    await screen.findByRole('heading', { name: 'This page is past the end of the results' })
    expect(screen.queryByText(/showing/i)).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Go to the first page' })).toHaveAttribute('data-variant', 'default')
  })
})
