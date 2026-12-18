/**
 * The app's one motion engine (GSAP). Every helper here:
 * - runs on first mount, or when its `key` changes (a route change), never on re-render;
 * - lasts under 600ms;
 * - animates only transform and opacity;
 * - jumps straight to the final state under prefers-reduced-motion;
 * - leaves content visible when scripts or animations do not run (it animates *from* hidden).
 * Unit tests run with motion off, so they always read the final state.
 */
import { useSyncExternalStore, type RefObject } from 'react'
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
 * Page enter: the elements marked `data-enter` inside the scope (or the scope itself when none
 * are marked) fade in and rise 12px, one after another. Runs again when `key` changes.
 */
export function usePageEnter(scope: RefObject<HTMLElement | null>, key?: unknown) {
  useGSAP(
    () => {
      const root = scope.current
      if (!root || !motionAllowed()) return
      const marked = root.querySelectorAll<HTMLElement>('[data-enter]')
      const targets = marked.length ? Array.from(marked) : [root]
      gsap.from(targets, { autoAlpha: 0, y: 12, duration: 0.42, ease: EASE, stagger: 0.05, clearProps: 'opacity,visibility,transform' })
    },
    { scope, dependencies: [key] },
  )
}

/**
 * Staggered fade and rise for a list or card grid: every element matching `selector` inside the
 * scope. The whole run stays under 600ms however long the list (the stagger shrinks to fit).
 */
export function useStagger(scope: RefObject<HTMLElement | null>, selector: string, key?: unknown) {
  useGSAP(
    () => {
      const root = scope.current
      if (!root || !motionAllowed()) return
      const items = root.querySelectorAll<HTMLElement>(selector)
      if (!items.length) return
      const duration = 0.35
      const each = Math.min(0.05, (0.58 - duration) / Math.max(items.length - 1, 1))
      gsap.from(items, { autoAlpha: 0, y: 10, duration, ease: EASE, stagger: each, clearProps: 'opacity,visibility,transform' })
    },
    { scope, dependencies: [key] },
  )
}

/**
 * Count the number in `ref` up from 0 to `value` once, writing `format(n)` as it goes and
 * `format(value)` at the end. Missing values (null or undefined) and zeros are skipped: they
 * stay as drawn. The element must already render `format(value)`, so the final text is in the
 * DOM before and after the animation. Runs again only when `key` or `value` changes.
 */
export function useCountUp(
  ref: RefObject<HTMLElement | null>,
  value: number | null | undefined,
  format: (n: number) => string,
  key?: unknown,
) {
  useGSAP(
    () => {
      const el = ref.current
      if (!el || value == null || value === 0 || !Number.isFinite(value) || !motionAllowed()) return
      const final = format(value)
      const state = { n: 0 }
      el.textContent = format(0)
      gsap.to(state, {
        n: value,
        duration: 0.55,
        ease: 'power2.out',
        onUpdate: () => { el.textContent = format(state.n) },
        onComplete: () => { el.textContent = final },
      })
      return () => { el.textContent = final }
    },
    { dependencies: [key, value] },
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
