import { useRef } from 'react'
import { render, screen } from '@testing-library/react'
import { motionAllowed, useCountUp, usePageEnter, useStagger } from '@/lib/motion'

function Counter({ value }: { value: number | null }) {
  const ref = useRef<HTMLSpanElement>(null)
  useCountUp(ref, value, (n) => Math.round(n).toLocaleString('en-GB'))
  return <span ref={ref} data-testid="n">{value == null ? '' : value.toLocaleString('en-GB')}</span>
}

function Page() {
  const ref = useRef<HTMLDivElement>(null)
  usePageEnter(ref)
  useStagger(ref, 'li')
  return (
    <div ref={ref}>
      <h1 data-enter>Title</h1>
      <ul><li>One</li><li>Two</li></ul>
    </div>
  )
}

describe('motion helpers', () => {
  it('stay off in unit tests, so tests read the final state', () => {
    expect(motionAllowed()).toBe(false)
  })

  it('count-up leaves the final number, a zero and a missing value as drawn', () => {
    const { rerender } = render(<Counter value={1093} />)
    expect(screen.getByTestId('n')).toHaveTextContent('1,093')
    rerender(<Counter value={0} />)
    expect(screen.getByTestId('n')).toHaveTextContent('0')
    rerender(<Counter value={null} />)
    expect(screen.getByTestId('n')).toHaveTextContent('')
  })

  it('page enter and stagger leave content visible', () => {
    render(<Page />)
    expect(screen.getByRole('heading', { name: 'Title' })).toBeVisible()
    expect(screen.getAllByRole('listitem')).toHaveLength(2)
    expect(screen.getByText('One').getAttribute('style')).toBeNull()
  })
})
