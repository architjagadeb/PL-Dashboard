export const AGES = [21, 23, 25] as const
export type AgeCap = (typeof AGES)[number]
export const DEFAULT_AGE: AgeCap = 23

export const nextHref = (star: string, age: AgeCap = DEFAULT_AGE) =>
  `/next?star=${encodeURIComponent(star)}${age === DEFAULT_AGE ? '' : `&age=${age}`}`

export function readNext(params: URLSearchParams): { star: string; age: AgeCap } {
  return { star: (params.get('star') ?? '').slice(0, 64), age: AGES.find((a) => String(a) === params.get('age')) ?? DEFAULT_AGE }
}
