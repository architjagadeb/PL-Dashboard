import { render } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter, useLocation } from 'react-router'
import App from '@/App'
import { type Mode, mode } from '@/state/mode'

// Test helper, never hot-reloaded.
// eslint-disable-next-line react/only-export-components
function Location() {
  const location = useLocation()
  return <output data-testid="location">{location.pathname + location.search}</output>
}

/** The whole app at a path, in scout mode unless told otherwise, with a fresh query cache and the current location exposed for assertions. */
export function renderApp(path: string, as: Mode = 'scout') {
  mode.set(as)
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <App />
        <Location />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}
