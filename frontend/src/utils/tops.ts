/** Tops and the tie range as lines and bands over the log plot. */
import type { TieView, TopView } from '@/typings/tie'

const COLORS = [1, 2, 3, 4, 5, 6].map((n) => `var(--color-top-${n})`)

/** The same color for a top's line and its agent step. */
export const topColor = (iteration: number) => COLORS[(iteration - 1) % COLORS.length]!

export interface TopLine {
  key: string
  /** Where the event sits on the seismic, which is where the tie puts it. */
  time: number
  color: string
  /** A top that is being tested and not yet kept. */
  dashed: boolean
}

export interface Overlay {
  range: [number, number] | null
  lines: TopLine[]
}

const lineOf = (top: TopView, dashed: boolean): TopLine => ({
  key: `${top.iteration}-${top.seismic_ms}`,
  time: top.seismic_ms,
  color: topColor(top.iteration),
  dashed,
})

/** Pixels along the plot as a straight line of time: `y = offset + slope * time`. */
export interface TimeScale {
  offset: number
  slope: number
}

/** The scale wellioviz drew, read back from two of its axis ticks. Null with fewer than two. */
export function fitTimeScale(ticks: { value: number; y: number }[]): TimeScale | null {
  const first = ticks[0]
  const last = ticks[ticks.length - 1]
  if (!first || !last || first.value === last.value) return null
  const slope = (last.y - first.y) / (last.value - first.value)
  return { offset: first.y - slope * first.value, slope }
}

export interface Geometry {
  band: { top: number; height: number } | null
  lines: (TopLine & { top: number })[]
}

/** Where the range band and the top lines go on one track, in pixels. */
export function overlayGeometry(
  overlay: Overlay,
  scale: TimeScale | null,
  [first, last]: [number, number],
): Geometry {
  if (!scale) return { band: null, lines: [] }
  const y = (time: number) => scale.offset + scale.slope * time
  let band: Geometry['band'] = null
  if (overlay.range) {
    const top = Math.max(overlay.range[0], first)
    const bottom = Math.min(overlay.range[1], last)
    if (bottom > top) band = { top: y(top), height: y(bottom) - y(top) }
  }
  const lines = overlay.lines
    .filter((line) => line.time >= first && line.time <= last)
    .map((line) => ({ ...line, top: y(line.time) }))
  return { band, lines }
}

export function buildOverlay(
  range: [number, number] | null,
  view: TieView | null,
  candidate: TieView | null,
): Overlay {
  const kept = view?.tops ?? []
  const lines = kept.map((top) => lineOf(top, false))
  for (const top of candidate?.tops ?? []) {
    if (!kept.some((k) => k.iteration === top.iteration)) lines.push(lineOf(top, true))
  }
  return { range, lines }
}
