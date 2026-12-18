import { Link } from 'react-router'

export function NotFound() {
  return (
    <section className="space-y-2">
      <h1 className="font-heading text-2xl font-semibold">Page not found</h1>
      <Link to="/" className="text-sm underline underline-offset-4">Back to search</Link>
    </section>
  )
}
