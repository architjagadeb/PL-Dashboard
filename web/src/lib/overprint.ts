const NARROW = /[iljtfrI1.,'’\-\s]/
const WIDE = /[mwMWQOØ]/
/** About how wide a text is in Radio Canada Big 700 at the head's tracking, in ems. */
const ems = (text: string) => Array.from(text).reduce((w, c) => w + (NARROW.test(c) ? 0.3 : WIDE.test(c) ? 0.74 : 0.54), 0)

/**
 * Sizes for a head of these lines, in percent of its container: as large as fits on the lines given,
 * and a field edge that falls inside the last letters of the widest one, so the text always crosses it.
 * Short names go larger, or they would end before the facts under them have room.
 */
export function overprintSizes(lines: string[], max = 20) {
  const widest = Math.max(0.5, ...lines.map(ems))
  const word = Math.max(1, ...lines.flatMap((l) => l.split(/\s+/)).map((w) => w.length))
  const size = Math.min(84 / widest, Math.max(max, Math.min(max * 1.3, 43 / widest)))
  const cut = Math.min(63, Math.max(31, widest * size * 0.78))
  return { size, cut, narrow: Math.min(21, 160 / word) }
}
