import { createClient } from '@supabase/supabase-js'

export const SESSION_KEY = 'pl-dashboard.account'

// Its own chunk, loaded only when someone signs in or already has (state/account.ts).
export const connect = () =>
  createClient(import.meta.env.VITE_SUPABASE_URL!, import.meta.env.VITE_SUPABASE_PUBLISHABLE_KEY!, {
    auth: { flowType: 'pkce', detectSessionInUrl: true, persistSession: true, autoRefreshToken: true, storageKey: SESSION_KEY },
  })

export type Supabase = ReturnType<typeof connect>
