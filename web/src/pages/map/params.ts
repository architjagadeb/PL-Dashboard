import type { Position } from '@/api/types'

const POSITIONS: Position[] = ['GKP', 'DEF', 'MID', 'FWD']
export const MINUTES = [450, 900] as const
const ID = /^[a-z0-9_]{1,64}$/

/** Two statistics that spread each position out. */
const AXES: Record<Position, [string, string]> = {
  GKP: ['saves', 'recoveries'],
  DEF: ['clearances_blocks_interceptions', 'expected_assists'],
  MID: ['tackles', 'expected_goal_involvements'],
  FWD: ['expected_assists', 'expected_goals'],
}

export interface MapState {
  position: Position
  x: string
  y: string
  minMinutes: number
}

export function readMap(params: URLSearchParams): MapState {
  const position = POSITIONS.find((p) => p === params.get('position')) ?? 'MID'
  const axis = (key: string, fallback: string) => {
    const id = params.get(key) ?? ''
    return ID.test(id) ? id : fallback
  }
  return {
    position, x: axis('x', AXES[position][0]), y: axis('y', AXES[position][1]),
    minMinutes: MINUTES.find((m) => String(m) === params.get('minutes')) ?? MINUTES[0],
  }
}

/** The default axes are left out, so changing position moves on to that position's own. */
export function writeMap(state: MapState): URLSearchParams {
  const params = new URLSearchParams({ position: state.position })
  if (state.x !== AXES[state.position][0]) params.set('x', state.x)
  if (state.y !== AXES[state.position][1]) params.set('y', state.y)
  if (state.minMinutes !== MINUTES[0]) params.set('minutes', String(state.minMinutes))
  return params
}

export const defaultAxes = (position: Position) => ({ x: AXES[position][0], y: AXES[position][1] })
