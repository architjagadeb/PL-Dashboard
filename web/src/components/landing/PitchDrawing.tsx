import { useEffect, useRef } from 'react'
import gsap from 'gsap'
import { motionAllowed } from '@/lib/motion'

// A football pitch in plan, in metres x 10 (105 x 68): halfway line, centre circle, both boxes.
const W = 1050
const H = 680
const MID = H / 2

function End({ flip }: { flip: boolean }) {
  // Penalty area 16.5 x 40.3, goal area 5.5 x 18.3, spot at 11, arc radius 9.15.
  const x = (v: number) => (flip ? W - v : v)
  const arcX = x(165)
  const dy = Math.sqrt(91.5 ** 2 - (165 - 110) ** 2)
  return (
    <>
      <rect x={flip ? W - 165 : 0} y={MID - 201.5} width={165} height={403} />
      <rect x={flip ? W - 55 : 0} y={MID - 91.5} width={55} height={183} />
      <circle cx={x(110)} cy={MID} r={3} className="fill-current" />
      <path d={`M ${arcX} ${MID - dy} A 91.5 91.5 0 0 ${flip ? 0 : 1} ${arcX} ${MID + dy}`} />
      <rect x={flip ? W : -20} y={MID - 36.6} width={20} height={73.2} />
    </>
  )
}

/**
 * The hero's background: a faint line drawing of a pitch, laid back in perspective, that leans a
 * little toward the pointer and brightens while the pointer moves. Decorative (aria-hidden). Still
 * under reduced motion; with scripts off it is simply drawn.
 */
export function PitchDrawing() {
  const frameRef = useRef<HTMLDivElement>(null)
  const linesRef = useRef<SVGGElement>(null)

  useEffect(() => {
    const frame = frameRef.current
    const lines = linesRef.current
    if (!frame || !lines || !motionAllowed()) return
    const host = frame.parentElement ?? frame
    const rotZ = gsap.quickTo(frame, 'rotationZ', { duration: 1.2, ease: 'power3.out' })
    const rotY = gsap.quickTo(frame, 'rotationY', { duration: 1.2, ease: 'power3.out' })
    const glow = gsap.quickTo(lines, 'opacity', { duration: 0.6, ease: 'power2.out' })
    let rest = 0
    function onMove(event: PointerEvent) {
      const box = host.getBoundingClientRect()
      const nx = (event.clientX - box.left) / box.width - 0.5
      const ny = (event.clientY - box.top) / box.height - 0.5
      rotZ(nx * -4)
      rotY(nx * 5 + ny * 2)
      glow(1)
      window.clearTimeout(rest)
      rest = window.setTimeout(() => glow(0.5), 500)
    }
    function onLeave() {
      rotZ(0)
      rotY(0)
      glow(0.5)
    }
    host.addEventListener('pointermove', onMove)
    host.addEventListener('pointerleave', onLeave)
    return () => {
      window.clearTimeout(rest)
      host.removeEventListener('pointermove', onMove)
      host.removeEventListener('pointerleave', onLeave)
      gsap.killTweensOf([frame, lines])
    }
  }, [])

  return (
    <div aria-hidden className="pointer-events-none absolute inset-0 overflow-hidden [perspective:1400px]">
      <div
        ref={frameRef}
        className="absolute top-[16%] left-[57%] w-[min(80rem,74%)] origin-center [transform:rotateX(52deg)] max-[60rem]:top-auto max-[60rem]:bottom-[-30%] max-[60rem]:left-[-20%] max-[60rem]:w-[140%]"
      >
        <svg viewBox={`-30 -30 ${W + 60} ${H + 60}`} className="block h-auto w-full text-muted-foreground" fill="none">
          <g
            ref={linesRef}
            stroke="currentColor"
            strokeWidth={1}
            vectorEffect="non-scaling-stroke"
            className="opacity-50 [&_*]:[vector-effect:non-scaling-stroke]"
          >
            <rect x={0} y={0} width={W} height={H} />
            <line x1={W / 2} y1={0} x2={W / 2} y2={H} />
            <circle cx={W / 2} cy={MID} r={91.5} />
            <circle cx={W / 2} cy={MID} r={3} className="fill-current" />
            <End flip={false} />
            <End flip />
          </g>
        </svg>
      </div>
      {/* Fades the drawing into the page at its far edge and under the text column. */}
      <div className="absolute inset-0 bg-[linear-gradient(to_bottom,var(--background)_0%,transparent_22%,transparent_78%,var(--background)_100%)]" />
    </div>
  )
}
