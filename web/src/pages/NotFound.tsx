import { Link } from 'react-router'

export function NotFound() {
  return (
    <section className="space-y-2">
      <h1 className="text-title font-semibold">Page not found</h1>
      <Link to="/" className="rounded-sm text-sm underline decoration-input underline-offset-4 hover:decoration-foreground">Back to search</Link>
    </section>
  )
}
