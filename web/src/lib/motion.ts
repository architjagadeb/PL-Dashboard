/**
 * The app's one motion engine (GSAP). Things move only when something changed: nothing plays because a
 * page opened. Every helper here:
 * - lasts under 600ms;
 * - animates only transform and opacity;
 * - jumps straight to the final state under prefers-reduced-motion;
 * - leaves content visible when scripts or animations do not run (it animates *from* hidden).
 * Unit tests run with motion off, so they always read the final state.
 */
import { useLayoutEffect, useRef, useSyncExternalStore, type RefObject } from 'react'
import gsap from 'gsap'
import { useGSAP } from '@gsap/react'

gsap.registerPlugin(useGSAP)

const QUERY = '(prefers-reduced-motion: reduce)'
const EASE = 'power3.out'

function subscribe(onChange: () => void) {
  const media = window.matchMedia(QUERY)
  media.addEventListener('change', onChange)
  return () => media.removeEventListener('change', onChange)
}

/** True when the user asks for reduced motion; follows changes live. */
export function usePrefersReducedMotion(): boolean {
  return useSyncExternalStore(subscribe, () => window.matchMedia(QUERY).matches, () => false)
}

let motionInTests = false
/** Tests only: let animations run in a unit test, to check the reduced-motion fallback itself. */
export function setMotionInTests(on: boolean) {
  motionInTests = on
}

/** Whether animations may run now: never under reduced motion, and in unit tests only when asked. */
export function motionAllowed(): boolean {
  if (import.meta.env.MODE === 'test' && !motionInTests) return false
  return typeof window !== 'undefined' && !window.matchMedia(QUERY).matches
}

/**
 * Rows that change places slide there. Rows are the scope's `[data-row]` elements, matched by that id;
 * a `[data-bar]` inside one grows or shrinks to its new width. The first draw never moves, new rows fade
 * in, and only `key` changing starts it, so other re-renders do nothing.
 */
export function useMoveRows(scope: RefObject<HTMLElement | null>, key: unknown) {
  const before = useRef<Map<string, { top: number; bar: number }> | null>(null)
  useLayoutEffect(() => {
    const root = scope.current
    if (!root) return
    const rows = Array.from(root.querySelectorAll<HTMLElement>('[data-row]'))
    gsap.killTweensOf([rows, rows.map((r) => r.querySelector('[data-bar]'))].flat().filter(Boolean))
    gsap.set(rows, { clearProps: 'transform,opacity,visibility' })
    const now = new Map(rows.map((r) => [r.dataset.row!, {
      top: r.offsetTop, bar: r.querySelector<HTMLElement>('[data-bar]')?.offsetWidth ?? 0,
    }]))
    const old = before.current
    before.current = now
    if (!old || !motionAllowed()) return
    for (const row of rows) {
      const from = old.get(row.dataset.row!)
      const to = now.get(row.dataset.row!)!
      if (!from) {
        gsap.from(row, { autoAlpha: 0, duration: 0.3, clearProps: 'opacity,visibility' })
        continue
      }
      if (from.top !== to.top) gsap.from(row, { y: from.top - to.top, duration: 0.45, ease: EASE, clearProps: 'transform' })
      const bar = row.querySelector('[data-bar]')
      if (bar && to.bar > 0 && from.bar !== to.bar) {
        gsap.from(bar, { scaleX: from.bar / to.bar, transformOrigin: '0 50%', duration: 0.45, ease: EASE, clearProps: 'transform' })
      }
    }
  }, [scope, key])
}

/** The element's new content settles in when `key` changes; the first draw is still. */
export function useSwap(ref: RefObject<HTMLElement | null>, key: unknown) {
  const last = useRef(key)
  useGSAP(
    () => {
      if (last.current === key) return
      last.current = key
      if (!ref.current || !motionAllowed()) return
      gsap.from(ref.current, { autoAlpha: 0, y: 14, duration: 0.3, ease: EASE, clearProps: 'opacity,visibility,transform' })
    },
    { dependencies: [key] },
  )
}

/**
 * A panel that slides open under its row: the panel drops 8px into place as it fades in, then the
 * elements marked `data-reveal` inside it follow, one after another. Runs once, when the panel
 * mounts (a user opening it), and finishes within 600ms. Closing is immediate.
 */
export function useSlideOpen(scope: RefObject<HTMLElement | null>) {
  useGSAP(
    () => {
      const root = scope.current
      if (!root || !motionAllowed()) return
      const tl = gsap.timeline({ defaults: { ease: EASE } })
      tl.from(root, { autoAlpha: 0, y: -8, duration: 0.26, clearProps: 'opacity,visibility,transform' })
      const items = root.querySelectorAll<HTMLElement>('[data-reveal]')
      if (items.length) {
        const each = Math.min(0.03, 0.12 / Math.max(items.length - 1, 1))
        tl.from(items, { autoAlpha: 0, y: 6, duration: 0.22, stagger: each, clearProps: 'opacity,visibility,transform' }, '-=0.12')
      }
    },
    { scope },
  )
}
