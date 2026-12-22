import { useRef } from 'react'
import { render, screen } from '@testing-library/react'
import gsap from 'gsap'
import { motionAllowed, setMotionInTests, useMoveRows, useSwap } from '@/lib/motion'

function List({ ids }: { ids: string[] }) {
  const ref = useRef<HTMLOListElement>(null)
  useMoveRows(ref, ids.join())
  return <ol ref={ref}>{ids.map((id) => <li key={id} data-row={id}>{id}</li>)}</ol>
}

function Name({ value }: { value: string }) {
  const ref = useRef<HTMLParagraphElement>(null)
  useSwap(ref, value)
  return <p ref={ref}>{value}</p>
}

function reducedMotion(reduce: boolean) {
  vi.spyOn(window, 'matchMedia').mockImplementation((q: string) => ({
    matches: reduce && q.includes('reduce'), media: q, onchange: null,
    addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {}, dispatchEvent: () => false,
  }) as unknown as MediaQueryList)
}

const running = () => gsap.globalTimeline.getChildren().length

describe('motion helpers', () => {
  beforeEach(() => {
    gsap.globalTimeline.clear()
    // jsdom has no layout: place each row by its position in the list.
    vi.spyOn(HTMLElement.prototype, 'offsetTop', 'get').mockImplementation(function (this: HTMLElement) {
      return this.parentElement ? Array.from(this.parentElement.children).indexOf(this) * 40 : 0
    })
  })
  afterEach(() => {
    setMotionInTests(false)
    vi.restoreAllMocks()
  })

  it('stay off in unit tests, so tests read the final state', () => {
    expect(motionAllowed()).toBe(false)
  })

  it('moves rows only when their order changes, never on the first draw', () => {
    setMotionInTests(true)
    reducedMotion(false)
    const { rerender } = render(<List ids={['a', 'b', 'c']} />)
    expect(running()).toBe(0)
    rerender(<List ids={['a', 'b', 'c']} />)
    expect(running()).toBe(0)
    rerender(<List ids={['b', 'a', 'c']} />)
    expect(running()).toBe(2)
    expect(screen.getByText('b').style.transform).toContain('40px')
  })

  it('puts rows straight in their new places under reduced motion', () => {
    setMotionInTests(true)
    reducedMotion(true)
    const { rerender } = render(<List ids={['a', 'b']} />)
    rerender(<List ids={['b', 'a', 'new']} />)
    expect(running()).toBe(0)
    expect(screen.getAllByRole('listitem').map((x) => x.textContent)).toEqual(['b', 'a', 'new'])
    expect(screen.getByText('new')).toBeVisible()
  })

  it('swaps a name in place, and jumps to it under reduced motion', () => {
    setMotionInTests(true)
    reducedMotion(false)
    const { rerender } = render(<Name value="One" />)
    expect(running()).toBe(0)
    rerender(<Name value="Two" />)
    expect(running()).toBe(1)
    gsap.globalTimeline.clear()
    reducedMotion(true)
    rerender(<Name value="Three" />)
    expect(running()).toBe(0)
    expect(screen.getByText('Three')).toBeInTheDocument()
  })
})
