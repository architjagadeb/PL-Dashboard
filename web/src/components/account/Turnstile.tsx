import { useEffect, useRef } from 'react'
import { turnstileKey } from '@/lib/accounts'

interface Api {
  render: (el: HTMLElement, options: Record<string, unknown>) => string
  remove: (id: string) => void
}
const SCRIPT = 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit'
let loading: Promise<Api> | undefined

function load(): Promise<Api> {
  loading ??= new Promise<Api>((resolve, reject) => {
    const script = document.createElement('script')
    script.src = SCRIPT
    script.onload = () => resolve((window as unknown as { turnstile: Api }).turnstile)
    script.onerror = () => { loading = undefined; script.remove(); reject(new Error('Turnstile did not load')) }
    document.head.append(script)
  })
  return loading
}

/** Cloudflare's check that a person is filling in the form. A pass is used once: remount it for another. */
export function Turnstile({ onToken, onFail }: { onToken: (token: string | null) => void; onFail: () => void }) {
  const box = useRef<HTMLDivElement>(null)
  const handlers = useRef({ onToken, onFail })
  useEffect(() => { handlers.current = { onToken, onFail } })
  useEffect(() => {
    let id: string | undefined
    let api: Api | undefined
    let gone = false
    load().then((loaded) => {
      if (gone || !box.current) return
      api = loaded
      id = api.render(box.current, {
        sitekey: turnstileKey(),
        theme: 'light',
        callback: (token: string) => handlers.current.onToken(token),
        'expired-callback': () => handlers.current.onToken(null),
        'error-callback': () => handlers.current.onFail(),
      })
    }).catch(() => { if (!gone) handlers.current.onFail() })
    return () => {
      gone = true
      if (id) api?.remove(id)
    }
  }, [])
  return <div ref={box} className="min-h-16" />
}
