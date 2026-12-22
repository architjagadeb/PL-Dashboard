import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { accountsOn } from '@/lib/accounts'
import { ownerLinks } from '@/lib/owner'

const LINK = 'inline-flex min-h-9 items-center underline underline-offset-4 decoration-input hover:decoration-foreground pointer-coarse:min-h-11'

/** What the site is, who made it, and their links. The sections are in the navbar. */
export function SiteFooter() {
  return (
    <footer className="bg-muted">
      <div className="mx-auto max-w-7xl px-8 py-12 max-[60rem]:px-6">
        <div className="grid grid-cols-[1.4fr_1.4fr_1fr] gap-x-12 gap-y-8 max-[60rem]:grid-cols-1">
          <Part title="What I built">
            <p>PL-Dashboard helps you find, compare and follow Premier League players. I built the data pipeline, the models behind similar players and forecasts, and this site.</p>
          </Part>
          <Part title="About me">
            <p>I’m Archit Jagadeb, a computer science student building at the intersection of AI, research and content.</p>
          </Part>
          <Part title="My links">
            <ul className="-mt-1.5">
              {ownerLinks().map((l) => <li key={l.label}><a href={l.href} className={LINK}>{l.label}</a></li>)}
            </ul>
          </Part>
        </div>
        <div className="mt-10 flex flex-wrap items-center gap-x-6 gap-y-1 text-sm text-muted-foreground">
          <p>Unofficial, and not connected to the Premier League or its clubs. Data: Fantasy Premier League.</p>
          {accountsOn() && (
            <nav aria-label="Legal" className="flex gap-6">
              <Link to="/privacy" className={LINK}>Privacy</Link>
              <Link to="/terms" className={LINK}>Terms</Link>
            </nav>
          )}
        </div>
      </div>
    </footer>
  )
}

function Part({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section>
      <h2 className="font-heading text-lg font-bold tracking-tight">{title}</h2>
      <div className="mt-2 max-w-md text-ink-2">{children}</div>
    </section>
  )
}
