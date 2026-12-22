/// <reference types="vite/client" />
interface ImportMetaEnv {
  readonly VITE_SUPABASE_URL?: string
  readonly VITE_SUPABASE_PUBLISHABLE_KEY?: string
  readonly VITE_SIGN_IN_METHODS?: string
  readonly VITE_CONTACT?: string
  readonly VITE_TURNSTILE_KEY?: string
}
