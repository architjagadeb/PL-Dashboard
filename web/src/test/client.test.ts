import { api, ApiError, directoryParams } from '@/api/client'

afterEach(() => vi.restoreAllMocks())

function mockFetch(status: number, body: unknown) {
  return vi.spyOn(globalThis, 'fetch').mockResolvedValue(
    new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } }),
  )
}

describe('api client', () => {
  it('builds directory query strings with repeated filters', () => {
    const qs = directoryParams({ q: ' saka ', position: ['DEF', 'MID'], club: ['1'], include_inactive: true, offset: 50 })
    expect(qs.toString()).toBe('q=saka&position=DEF&position=MID&club=1&include_inactive=true&offset=50')
    expect(directoryParams({ q: '   ' }).toString()).toBe('')
  })

  it('calls relative /api/v1 URLs', async () => {
    const fetch = mockFetch(200, { ok: true })
    await api.similar('13', 5)
    expect(fetch).toHaveBeenCalledWith('/api/v1/players/13/similar?limit=5', expect.anything())
  })

  it('posts comparisons as JSON', async () => {
    const fetch = mockFetch(200, {})
    await api.compare(['1', '2'])
    const [, init] = fetch.mock.calls[0]
    expect(init?.method).toBe('POST')
    expect(JSON.parse(String(init?.body))).toEqual({ player_ids: ['1', '2'] })
  })

  it('turns problem details into an ApiError', async () => {
    mockFetch(404, { code: 'player_not_found', detail: 'There is no player with this ID.', status: 404 })
    const error = await api.player('999').catch((e: unknown) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect((error as ApiError).code).toBe('player_not_found')
    expect((error as ApiError).message).toBe('There is no player with this ID.')
  })

  it('reports an unreachable API as a network error', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('Failed to fetch'))
    const error = (await api.players().catch((e: unknown) => e)) as ApiError
    expect(error.code).toBe('network_error')
    expect(error.message).toMatch(/could not be reached/)
  })
})

describe('reference', () => {
  it('reads /api/v1/reference', async () => {
    const fetch = mockFetch(200, { clubs: [], positions: [] })
    await api.reference()
    expect(fetch).toHaveBeenCalledWith('/api/v1/reference', expect.anything())
  })
})
