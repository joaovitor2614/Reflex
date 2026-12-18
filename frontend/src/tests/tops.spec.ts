import { describe, expect, it } from 'vitest'

import { view } from '@/tests/fixtures'
import { buildOverlay, fitTimeScale, overlayGeometry, topColor } from '@/utils/tops'

const top = (iteration: number, seismic_ms = 10) => ({ well_ms: 8, seismic_ms, iteration })

describe('tops overlay', () => {
  it('gives each step its own color and starts over after the palette', () => {
    expect(topColor(1)).toBe('var(--color-top-1)')
    expect(topColor(6)).toBe('var(--color-top-6)')
    expect(topColor(7)).toBe(topColor(1))
    expect(topColor(2)).not.toBe(topColor(1))
  })

  it('draws kept tops where the seismic has the event, in the color of their step', () => {
    const { lines, range } = buildOverlay([4, 16], { ...view, tops: [top(2, 12)] }, null)

    expect(range).toEqual([4, 16])
    expect(lines).toEqual([{ key: '2-12', time: 12, color: topColor(2), dashed: false }])
  })

  it('draws the top being tested dashed, and only until it is kept', () => {
    const testing = { ...view, tops: [top(1), top(3, 14)] }

    const during = buildOverlay(null, { ...view, tops: [top(1)] }, testing).lines
    expect(during.map((l) => [l.time, l.dashed])).toEqual([
      [10, false],
      [14, true],
    ])

    const after = buildOverlay(null, testing, testing).lines
    expect(after.every((l) => !l.dashed)).toBe(true)
    expect(after).toHaveLength(2)
  })

  it('has nothing to draw before the agent chose', () => {
    expect(buildOverlay(null, view, null)).toEqual({ range: null, lines: [] })
  })

  it('reads the drawn time scale back from the first and last tick', () => {
    const scale = fitTimeScale([
      { value: 8, y: 16 },
      { value: 9, y: 111 },
      { value: 12, y: 396 },
    ])

    expect(scale).toEqual({ offset: -744, slope: 95 })
    expect(fitTimeScale([{ value: 8, y: 16 }])).toBeNull()
    expect(fitTimeScale([])).toBeNull()
  })

  it('places the band and the lines with that scale and clips them to the data', () => {
    const scale = { offset: -744, slope: 95 }
    const overlay = buildOverlay([6, 11], { ...view, tops: [top(1, 10), top(2, 20)] }, null)
    const geometry = overlayGeometry(overlay, scale, [8, 12])

    // The range starts before the data, so the band starts at the first sample.
    expect(geometry.band).toEqual({ top: 16, height: 95 * 3 })
    expect(geometry.lines.map((line) => line.top)).toEqual([206])
    expect(overlayGeometry(overlay, null, [8, 12])).toEqual({ band: null, lines: [] })
  })
})
