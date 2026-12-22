import type { ShortlistEntry } from '@/state/shortlist'

/** A stand-in for the Supabase client: one table, one session. Test-only. */
export function fakeSupabase() {
  type Session = { access_token: string; user: { id: string; email: string } } | null
  let session: Session = null
  let listener: ((event: string, session: Session) => void) | undefined
  const fake = {
    rows: [] as ShortlistEntry[],
    fail: {} as { list?: object; add?: object; remove?: object; auth?: object; rpc?: object },
    calls: [] as [string, unknown][],
    hold: null as Promise<void> | null,
    emit(next: Session, event = 'SIGNED_IN') {
      session = next
      listener?.(event, session)
    },
    signIn: (id = 'user-1') => fake.emit({ access_token: `token-${id}`, user: { id, email: `${id}@example.com` } }),
    client: null as unknown,
  }
  const answer = (name: string) => async (args: unknown) => {
    fake.calls.push([name, args])
    return { data: {}, error: fake.fail.auth ?? null }
  }
  fake.client = {
    auth: {
      onAuthStateChange(next: typeof listener) {
        listener = next
        queueMicrotask(() => next?.('INITIAL_SESSION', session))
      },
      getSession: async () => ({ data: { session } }),
      signInWithOAuth: answer('oauth'),
      signInWithPassword: answer('password'),
      signUp: answer('signup'),
      signInWithOtp: answer('otp'),
      resetPasswordForEmail: async (email: string, options: unknown) => answer('reset')({ email, options }),
      verifyOtp: async (args: unknown) => {
        const result = await answer('verify')(args)
        if (!result.error) fake.signIn()
        return result
      },
      updateUser: answer('update'),
      signOut: async (args: unknown) => {
        const result = await answer('signout')(args)
        if (!result.error) fake.emit(null, 'SIGNED_OUT')
        return result
      },
    },
    rpc: async (name: string) => {
      fake.calls.push(['rpc', name])
      return { error: fake.fail.rpc ?? null }
    },
    from: () => ({
      select: () => ({
        order: async () => {
          await fake.hold
          return { data: fake.fail.list ? null : [...fake.rows], error: fake.fail.list ?? null }
        },
      }),
      upsert: async (entries: ShortlistEntry[]) => {
        fake.calls.push(['add', entries.map((e) => e.player_id)])
        if (!fake.fail.add) fake.rows.push(...entries.filter((e) => !fake.rows.some((r) => r.player_id === e.player_id)))
        return { error: fake.fail.add ?? null }
      },
      delete: () => ({
        eq: async (_: string, id: string) => {
          fake.calls.push(['remove', id])
          if (!fake.fail.remove) fake.rows = fake.rows.filter((r) => r.player_id !== id)
          return { error: fake.fail.remove ?? null }
        },
      }),
    }),
  }
  return fake
}
