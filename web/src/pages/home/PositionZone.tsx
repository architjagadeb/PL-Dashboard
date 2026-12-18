import type { Position } from '@/api/types'

// Where each position plays, as a shaded zone on a small pitch drawn like the hero's (plan view, 105 x 68).
const ZONES: Record<Position, { x: number; w: number }> = {
  GKP: { x: 0, w: 16.5 },
  DEF: { x: 0, w: 35 },
  MID: { x: 30, w: 45 },
  FWD: { x: 70, w: 35 },
}

export function PositionZone({ position }: { position: Position }) {
  const zone = ZONES[position]
  return (
    <svg aria-hidden viewBox="-2 -2 109 72" className="block h-auto w-full text-muted-foreground" fill="none">
      <rect x={zone.x} y={0} width={zone.w} height={68} className="fill-muted transition-colors duration-120 group-hover:fill-input/40" />
      <g stroke="currentColor" strokeWidth={1} className="[&_*]:[vector-effect:non-scaling-stroke]">
        <rect x={0} y={0} width={105} height={68} />
        <line x1={52.5} y1={0} x2={52.5} y2={68} />
        <circle cx={52.5} cy={34} r={9.15} />
        <rect x={0} y={13.85} width={16.5} height={40.3} />
        <rect x={88.5} y={13.85} width={16.5} height={40.3} />
        <rect x={0} y={24.85} width={5.5} height={18.3} />
        <rect x={99.5} y={24.85} width={5.5} height={18.3} />
      </g>
    </svg>
  )
}
