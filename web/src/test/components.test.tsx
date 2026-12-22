import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { ApiError } from '@/api/client'
import { StatValueText } from '@/components/scout/StatValueText'
import { NoticeList } from '@/components/scout/Notice'
import { PlayerCell } from '@/components/scout/PlayerCell'
import { RowActions } from '@/components/scout/RowActions'
import { CompareTray } from '@/components/scout/CompareTray'
import { EmptyState, ErrorState, LoadingRows } from '@/components/scout/states'
import { compareSelection } from '@/state/compare'
import { mode } from '@/state/mode'
import { shortlist } from '@/state/shortlist'
import { makePlayer } from '@/test/fixtures/players'

const wrap = (ui: React.ReactNode) => render(<MemoryRouter>{ui}</MemoryRouter>)

beforeEach(() => {
  localStorage.clear()
  sessionStorage.clear()
  shortlist.reset()
  mode.set('scout') // the shortlist belongs to scout mode
  compareSelection.reset()
})

describe('StatValueText', () => {
  it('prints recorded figures, keeping a real zero', () => {
    const { container } = render(<>
      <StatValueText stat={{ value: 0, state: 'recorded' }} />
      <StatValueText stat={{ value: 0.4567, state: 'recorded' }} decimals={2} />
      <StatValueText stat={{ value: 1234, state: 'recorded' }} unit="minutes" />
      <StatValueText stat={{ value: 5, state: 'recorded' }} unit="count" />
    </>)
    expect(container.textContent).toBe('00.461,234\u2009min5')
  })

  it.each([
    ['missing', /missing from the data/i],
    ['not_recorded', /not recorded by the data provider/i],
    ['undefined', /no minutes played/i],
  ] as const)('shows a dash and the reason for %s values, never zero', (state, reason) => {
    const { container } = render(<StatValueText stat={{ value: null, state }} />)
    expect(container.querySelector('[data-mark="no-value"]')).toBeInTheDocument()
    expect(container).not.toHaveTextContent(/\d/)
    expect(screen.getByText(reason)).toHaveClass('sr-only')
    expect(container.firstChild).toHaveAttribute('title')
  })
})

describe('NoticeList', () => {
  it('shows notices in order and can leave some out', () => {
    render(<NoticeList notices={[
      { code: 'a', message: 'First note.' }, { code: 'b', message: 'Second note.' }, { code: 'c', message: 'Third note.' },
    ]} omit={['b']} />)
    const region = screen.getByRole('region', { name: /notes on this data/i })
    expect(region).toHaveTextContent('First note.Third note.')
  })

  it('renders nothing when there is nothing to say', () => {
    const { container } = render(<NoticeList notices={[{ code: 'a', message: 'x' }]} omit={['a']} />)
    expect(container).toBeEmptyDOMElement()
  })
})

describe('PlayerCell', () => {
  it('links the name to the profile, with club and position', () => {
    wrap(<PlayerCell player={makePlayer({ player_id: 'a/1' })} />)
    expect(screen.getByRole('link', { name: 'Test Player' })).toHaveAttribute('href', '/players/a%2F1')
    expect(screen.getByText('Midfielder', { exact: false })).toHaveTextContent('ALP, Midfielder')
    expect(screen.queryByText('No longer listed')).not.toBeInTheDocument()
  })

  it('flags players no longer listed, in words', () => {
    wrap(<PlayerCell player={makePlayer({ lifecycle_status: 'inactive' })} />)
    expect(screen.getByText('No longer listed')).toBeInTheDocument()
  })
})

describe('RowActions and CompareTray', () => {
  it('adds to and removes from the shortlist, without duplicates', async () => {
    wrap(<RowActions player={makePlayer()} />)
    await userEvent.click(screen.getByRole('button', { name: 'Shortlist Test Player' }))
    expect(shortlist.entries().map((e) => e.player_id)).toEqual(['1'])
    shortlist.add('1')
    expect(shortlist.entries()).toHaveLength(1)
    const remove = screen.getByRole('button', { name: 'Shortlist Test Player' })
    expect(remove).toHaveAttribute('aria-pressed', 'true')
    await userEvent.click(remove)
    expect(shortlist.entries()).toEqual([])
  })

  it('builds a comparison of 2 to 4 players in the tray', async () => {
    const players = ['1', '2', '3', '4', '5'].map((id) => makePlayer({ player_id: id, display_name: `Player ${id}` }))
    wrap(<>{players.map((p) => <RowActions key={p.player_id} player={p} />)}<CompareTray /></>)
    expect(screen.queryByRole('complementary')).not.toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Compare Player 1' }))
    const tray = screen.getByRole('complementary', { name: /chosen for comparison/i })
    expect(tray).toHaveTextContent('Choose one more player')
    expect(screen.getByRole('button', { name: /^compare$/i })).toBeDisabled()

    for (const id of ['2', '3', '4']) await userEvent.click(screen.getByRole('button', { name: `Compare Player ${id}` }))
    expect(screen.getByRole('button', { name: 'Compare Player 5' })).toBeDisabled()
    expect(screen.getByRole('button', { name: /^compare$/i })).toBeEnabled()

    await userEvent.click(within(tray).getByRole('button', { name: 'Remove Player 2 from comparison' }))
    expect(compareSelection.items().map((x) => x.player_id)).toEqual(['1', '3', '4'])
    expect(screen.getByRole('button', { name: 'Compare Player 5' })).toBeEnabled()
  })
})

describe('data states', () => {
  it('announces loading', () => {
    render(<LoadingRows label="Loading players" />)
    expect(screen.getByRole('status')).toHaveTextContent('Loading players')
  })

  it('offers the action that fills an empty region', () => {
    render(<EmptyState title="No players match" action={<button>Clear all</button>}>Try fewer filters.</EmptyState>)
    expect(screen.getByRole('heading', { name: 'No players match' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Clear all' })).toBeInTheDocument()
  })

  it('tells the scout to start the API when it cannot be reached, and retries', async () => {
    const retry = vi.fn()
    render(<ErrorState error={new ApiError(0, null, 'unreachable')} onRetry={retry} />)
    expect(screen.getByRole('alert')).toHaveTextContent(/local API is not running/i)
    await userEvent.click(screen.getByRole('button', { name: /try again/i }))
    expect(retry).toHaveBeenCalledOnce()
  })

  it('shows the API problem detail for other errors', () => {
    const problem = { type: 'x', title: 'Not found', status: 404, detail: 'No player with that ID.', code: 'player_not_found' }
    render(<ErrorState error={new ApiError(404, problem, problem.detail)} />)
    expect(screen.getByRole('alert')).toHaveTextContent('Player not foundNo player with that ID.')
  })
})
