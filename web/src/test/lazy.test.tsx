import { Suspense } from 'react'
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { PageLoading } from '@/components/scout/states'
import { lazyPage } from '@/lib/lazy-page'

function Hello({ name }: { name: string }) {
  return <h1>Hello {name}</h1>
}

describe('route-level lazy loading', () => {
  it('shows the page loading state until the code arrives, then the page', async () => {
    let finish!: () => void
    const Page = lazyPage(() => new Promise<typeof Hello>((resolve) => { finish = () => resolve(Hello) }))
    render(<MemoryRouter><Suspense fallback={<PageLoading />}><Page name="Ada" /></Suspense></MemoryRouter>)
    expect(screen.getByRole('status')).toHaveTextContent('Loading page')
    finish()
    expect(await screen.findByRole('heading', { name: 'Hello Ada' })).toBeInTheDocument()
    expect(screen.queryByRole('status')).not.toBeInTheDocument()
  })

  it('renders a preloaded page at once, without the loading state', async () => {
    const load = vi.fn(async () => Hello)
    const Page = lazyPage(load)
    await Promise.all([Page.preload(), Page.preload()])
    expect(load).toHaveBeenCalledOnce()
    render(<MemoryRouter><Suspense fallback={<PageLoading />}><Page name="Ada" /></Suspense></MemoryRouter>)
    expect(screen.getByRole('heading', { name: 'Hello Ada' })).toBeInTheDocument()
    expect(screen.queryByRole('status')).not.toBeInTheDocument()
  })
})
