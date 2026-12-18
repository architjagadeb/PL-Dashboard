import { useEffect, useRef } from 'react'
import { basket, drawer, loupe, plot, query, sieve } from '@lucasmarkes/hairline'

// Hairline's React wrapper builds all 33 figures; mounting the six we use keeps the rest out of the bundle.
const FIGURES = { basket, drawer, loupe, plot, query, sieve }

export type FigureName = keyof typeof FIGURES

/**
 * One Hairline line drawing for an empty state, loaded on demand so the figures stay out of the
 * main bundle. Its colours are the app's own tokens (set on .empty-figure in index.css).
 */
export default function EmptyFigure({ name }: { name: FigureName }) {
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const figure = FIGURES[name](ref.current!, { intensity: 0.35 })
    return () => figure.destroy()
  }, [name])
  return <div ref={ref} className="aspect-[5/4] w-full" />
}
