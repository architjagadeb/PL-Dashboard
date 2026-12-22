import { screen, within } from '@testing-library/react'
import { headline } from '@/lib/card'
import { overprintSizes } from '@/lib/overprint'
import { fakeApi, makePercentiles, makeProfile } from '@/test/fixtures/api'
import { makePlayer } from '@/test/fixtures/players'
import { renderApp } from '@/test/render'

const player = makePlayer({ player_id: '7', display_name: 'Tester' })
afterEach(() => vi.restoreAllMocks())

describe('player header', () => {
  it('shows the highest percentile, naming the statistic and the group', async () => {
    const p = makePercentiles(player)
    fakeApi([player], { 7: makeProfile(player) }, {}, { percentiles: { 7: p } })
    renderApp('/players/7')
    const header = (await screen.findByRole('heading', { level: 1, name: 'Tester' })).closest('header')!
    const best = headline(makeProfile(player), p)!
    expect(await within(header).findByText(best.value)).toBeInTheDocument()
    expect(within(header).getByText(best.label)).toBeInTheDocument()
    expect(header).toHaveTextContent(/The highest of this player’s percentiles, among midfielders with \d+\+ minutes/)
  })

  it('uses a season total without percentiles, and nothing when none is recorded', () => {
    const profile = makeProfile(player)
    const total = headline(profile, { ...makePercentiles(player), status: 'abstained' as never, items: [] })!
    expect(total.note).toMatch(/^Season total/)
    const none = { ...profile, season_stats: profile.season_stats.map((s) => ({ ...s, total: { value: null, state: 'missing' as const } })) }
    expect(headline(none)).toBeNull()
  })

  it('steps long names down and keeps the field edge inside the page', () => {
    const [short, long] = [overprintSizes(['Pau']), overprintSizes(['Bartholomew-Featherstone X'])]
    expect(long.size).toBeLessThan(short.size)
    for (const s of [short, long]) {
      expect(s.cut).toBeGreaterThanOrEqual(30)
      expect(s.cut).toBeLessThanOrEqual(63)
    }
  })
})
