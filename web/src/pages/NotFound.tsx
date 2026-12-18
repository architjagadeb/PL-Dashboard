import { Link } from 'react-router'
import { EmptyState } from '@/components/scout/states'
import { Button } from '@/components/ui/button'

export function NotFound() {
  return (
    <EmptyState
      as="h1"
      figure="query"
      title="Page not found"
      action={<Button asChild><Link to="/">Back to search</Link></Button>}
    >
      This address is not a page in PL-Dashboard.
    </EmptyState>
  )
}
