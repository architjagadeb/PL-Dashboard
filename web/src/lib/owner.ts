import { contactAddress } from '@/lib/accounts'

/** The maker's links in the footer. */
const LINKS = [
  { label: 'Portfolio', href: 'https://architjagadeb.vercel.app/' },
  { label: 'Buy me a coffee', href: 'https://buymeacoffee.com/architjagadeb' },
]

/** The email address comes from the build's settings, so it is not in the public code; without one the link is left out. */
export function ownerLinks() {
  const email = contactAddress()
  return [...LINKS, { label: 'Email me', href: email && `mailto:${email}` }].filter((l) => l.href)
}
