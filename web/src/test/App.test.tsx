import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter, useLocation } from 'react-router'
import App from '@/App'

function Location() {
  const location = useLocation()
  return <output data-testid="location">{location.pathname + location.search}</output>
}

function renderAt(path: string) {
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

describe('app shell', () => {
  it('shows the home page with position links and the local-use note', () => {
    renderAt('/')
    expect(screen.getByRole('heading', { level: 1, name: /find statistical/i })).toBeInTheDocument()
    const browse = screen.getByRole('navigation', { name: /browse by position/i })
    expect(within(browse).getByRole('link', { name: 'Midfielders' })).toHaveAttribute('href', '/players?position=MID')
    expect(screen.getByText(/not tactical role or quality/i)).toBeInTheDocument()
  })

  it('routes each screen and highlights the current section', () => {
    renderAt('/compare')
    expect(screen.getByRole('heading', { name: 'Compare' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Compare' })).toHaveAttribute('aria-current', 'page')
  })

  it('sends the header search to the directory', async () => {
    renderAt('/')
    await userEvent.type(screen.getByRole('textbox', { name: /search players/i }), '  rice {Enter}')
    expect(screen.getByTestId('location')).toHaveTextContent('/players?q=rice')
  })

  it('shows a not-found page for unknown paths', () => {
    renderAt('/nowhere')
    expect(screen.getByRole('heading', { name: /page not found/i })).toBeInTheDocument()
  })
})
