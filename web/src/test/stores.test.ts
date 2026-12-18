import { shortlist } from '@/state/shortlist'
import { compareHref, compareSelection } from '@/state/compare'

beforeEach(() => {
  localStorage.clear()
  sessionStorage.clear()
  shortlist.reset()
  compareSelection.reset()
})

describe('shortlist store', () => {
  it('persists IDs and save times to local storage (AC-089)', () => {
    shortlist.add('7', new Date('2026-12-18T10:00:00Z'))
    shortlist.reset() // as if the app were reopened
    expect(shortlist.entries()).toEqual([{ player_id: '7', added_at: '2026-12-18T10:00:00.000Z' }])
    expect(JSON.parse(localStorage.getItem('pl-dashboard.shortlist')!)).toEqual({
      version: 1, entries: [{ player_id: '7', added_at: '2026-12-18T10:00:00.000Z' }],
    })
  })

  it('prevents duplicates and removes safely (AC-086, AC-088)', () => {
    shortlist.add('1'); shortlist.add('2'); shortlist.add('1')
    shortlist.remove('99')
    expect(shortlist.entries().map((e) => e.player_id)).toEqual(['1', '2'])
    shortlist.remove('1')
    expect(shortlist.entries().map((e) => e.player_id)).toEqual(['2'])
  })

  it('restores a removed entry to its place (undo)', () => {
    shortlist.add('1'); shortlist.add('2'); shortlist.add('3')
    const entry = shortlist.entries()[1]
    shortlist.remove('2')
    shortlist.restore(entry, 1)
    expect(shortlist.entries().map((e) => e.player_id)).toEqual(['1', '2', '3'])
  })

  it.each([
    ['not JSON', '{oops'],
    ['wrong shape', '[1,2,3]'],
    ['unknown version', '{"version":9,"entries":[]}'],
  ])('starts empty when stored data is %s (AC-091)', (_, text) => {
    localStorage.setItem('pl-dashboard.shortlist', text)
    expect(shortlist.entries()).toEqual([])
    shortlist.add('1')
    expect(shortlist.entries().map((e) => e.player_id)).toEqual(['1'])
  })

  it('keeps valid entries and drops bad or duplicate ones (AC-091)', () => {
    localStorage.setItem('pl-dashboard.shortlist', JSON.stringify({
      version: 1, entries: [{ player_id: '1', added_at: 'x' }, { player_id: 5 }, null, { player_id: '1' }, { player_id: '2' }],
    }))
    expect(shortlist.entries().map((e) => e.player_id)).toEqual(['1', '2'])
  })
})

describe('compare selection', () => {
  const p = (id: string) => ({ player_id: id, display_name: `Player ${id}` })

  it('holds at most four distinct players, in the order chosen', () => {
    expect(['1', '2', '1', '3', '4', '5'].map((id) => compareSelection.add(p(id)))).toEqual([true, true, false, true, true, false])
    expect(compareSelection.items().map((x) => x.player_id)).toEqual(['1', '2', '3', '4'])
  })

  it('lives in session storage and ignores corrupt data', () => {
    compareSelection.add(p('1'))
    expect(sessionStorage.getItem('pl-dashboard.compare')).toContain('"1"')
    sessionStorage.setItem('pl-dashboard.compare', '{"bad":true}')
    compareSelection.reset()
    expect(compareSelection.items()).toEqual([])
  })

  it('builds the compare URL with encoded IDs', () => {
    expect(compareHref(['1', 'a,b'])).toBe('/compare?ids=1,a%2Cb')
  })
})
