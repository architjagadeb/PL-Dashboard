import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { contactAddress, signInMethods, turnstileKey } from '@/lib/accounts'
import { useDocumentTitle } from '@/lib/title'

const UPDATED = '22 December 2026'

function Page({ title, children }: { title: string; children: ReactNode }) {
  useDocumentTitle(title)
  return (
    <article className="max-w-prose space-y-10 text-ink-2 [&_a]:text-foreground [&_a]:underline [&_a]:underline-offset-4 [&_h2]:text-section [&_h2]:text-foreground [&_li]:mt-2 [&_p]:mt-3 [&_ul]:mt-3 [&_ul]:list-disc [&_ul]:pl-5">
      <header>
        <h1 className="text-title text-foreground">{title}</h1>
        <p>Last changed {UPDATED}.</p>
      </header>
      {children}
    </article>
  )
}

const Contact = () => <a href={`mailto:${contactAddress()}`}>{contactAddress()}</a>

export function Privacy() {
  const methods = signInMethods()
  const providers = [methods.includes('google') && 'Google', methods.includes('x') && 'X'].filter(Boolean).join(' or ')
  return (
    <Page title="Privacy">
      <section>
        <h2>Who runs this</h2>
        <p>PL-Dashboard is an unofficial fan project run by one person. For anything about your data, write to <Contact />.</p>
      </section>
      <section>
        <h2>Without an account</h2>
        <p>
          There are no adverts, trackers or visitor statistics. Your browser remembers whether you use fan or scout mode and which players you
          picked to compare. That stays in your browser.
        </p>
        <p>
          The site is hosted by Vercel. Like any web host, it handles your internet address to send you the pages and to stop abuse, and may keep
          it in its logs for a time.
        </p>
      </section>
      <section>
        <h2>With an account</h2>
        <ul>
          <li>Your email address, to recognise you when you sign in.</li>
          {providers && <li>If you use {providers}: your account number there, and your name and picture, which it sends with your email address. The site does not show or use the name or picture.</li>}
          {methods.includes('password') && <li>If you choose a password: a scrambled form of it, which cannot be read back.</li>}
          <li>When you signed up and last signed in, and technical records of sign-ins, such as internet address and browser type, for security.</li>
          <li>The players on your shortlist and when you added them.</li>
        </ul>
        <p>This is needed to give you the account you asked for and to keep it safe. It is not sold, shared for advertising or used to contact you about anything else.</p>
        <p>
          It is stored for us by Supabase, which runs the sign-in and the database. While you are signed in, your browser keeps a sign-in key and a
          copy of your shortlist; signing out removes both.
          {turnstileKey() && ' The email forms use Cloudflare Turnstile to check that a person is filling them in.'}
        </p>
        <p>These companies work in several countries, so your data may be handled outside your own.</p>
      </section>
      <section>
        <h2>Deleting it, and your rights</h2>
        <p>
          <Link to="/account">Your account page</Link> deletes the account and its shortlist at once. Backups and logs held by the companies above may
          last a little longer. Until you delete it, the account is kept.
        </p>
        <p>
          You can also ask for a copy of your data, a correction or its deletion by writing to <Contact />. If you are unhappy with the answer, you can complain
          to your data protection authority; in the UK that is the Information Commissioner’s Office.
        </p>
      </section>
    </Page>
  )
}

export function Terms() {
  return (
    <Page title="Terms">
      <section>
        <h2>What this is</h2>
        <p>
          PL-Dashboard is a free, unofficial fan project. It is not connected to, or approved by, the Premier League, Fantasy Premier League or any club.
        </p>
      </section>
      <section>
        <h2>The figures</h2>
        <p>
          Statistics can be late, incomplete or wrong. Forecasts and similar players are estimates from past matches, not facts or advice. Do not rely on
          them for betting or any decision that matters.
        </p>
      </section>
      <section>
        <h2>Using the site</h2>
        <ul>
          <li>Keep your sign-in to yourself, and use only your own email address.</li>
          <li>Do not copy the data in bulk, overload the site or try to reach other people’s accounts.</li>
          <li>You can delete your account at any time. An account that breaks these terms may be closed.</li>
        </ul>
      </section>
      <section>
        <h2>No promises</h2>
        <p>
          The site is offered as it is. It may change, stop working or close without notice. Nothing here limits any right the law gives you.
        </p>
        <p>Questions: <Contact />. See also <Link to="/privacy">privacy</Link>.</p>
      </section>
    </Page>
  )
}
