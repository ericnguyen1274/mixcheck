// Dark navy through violet and pink to warm orange, as [position, r, g, b].
const STOPS: [number, number, number, number][] = [
  [0, 12, 13, 38],
  [0.35, 52, 36, 128],
  [0.6, 139, 80, 220],
  [0.8, 240, 100, 170],
  [1, 255, 215, 140],
]
export const FLOOR_DB = -90

/** Colour for a level between FLOOR_DB and 0. */
export function colorFor(db: number): [number, number, number] {
  const position = Math.min(1, Math.max(0, (db - FLOOR_DB) / -FLOOR_DB))
  const upper = Math.max(
    1,
    STOPS.findIndex((stop) => stop[0] >= position),
  )
  const [p0, ...low] = STOPS[upper - 1]
  const [p1, ...high] = STOPS[upper]
  const mix = (position - p0) / (p1 - p0)
  return low.map((value, i) => Math.round(value + (high[i] - value) * mix)) as [
    number,
    number,
    number,
  ]
}
