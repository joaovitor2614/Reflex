import { describe, expect, it } from 'vitest'

import { WIGGLE_TRACES } from '@/constants/plot'
import { buildTracks, loggedSamples, timeChange, toTemplate, wiggleTrack } from '@/utils/tracks'
import { view } from '@/tests/fixtures'

describe('log plot tracks', () => {
  it('keeps only the times where every log exists', () => {
    expect(loggedSamples(view)).toEqual([1, 2, 3, 4])
  })

  it('gives every track the same time axis', () => {
    const times = buildTracks(view, view).map((track) => track.data.map((row) => row.TWT))

    expect(times.every((t) => t.join() === '4,8,12,16')).toBe(true)
  })

  it('draws the wiggle as repeated traces with filled positive lobes only', () => {
    const track = wiggleTrack('s', 'Seismic', 100, [0, 4], [1, -1], 'black', true, 1)

    expect(track.fills).toHaveLength(WIGGLE_TRACES)
    expect(track.data[0]!.lobe2).toBeGreaterThan(2)
    expect(track.data[1]!.lobe2).toBe(2)
    expect(track.data[1]!.trace2).toBeLessThan(2)
  })

  it('leaves the synthetic unfilled', () => {
    const synthetic = buildTracks(view, view).find((track) => track.id === 'synthetic')

    expect(synthetic?.fills).toEqual([])
  })

  it('measures how far the time of a depth moved', () => {
    expect(timeChange(view, 4)).toBe(4)
    expect(timeChange(view, 14)).toBe(6)
    expect(timeChange(view, 40)).toBe(6)
  })

  it('draws at the size it is given', () => {
    const [sonic] = buildTracks(view, view)

    const [template] = toTemplate(sonic!, 'id', false, { width: 320, height: 500 })

    expect(template).toMatchObject({ curve_box: { width: 320, height: 500 } })
  })

  it('writes each track name in the color of its line', () => {
    const colors = Object.fromEntries(buildTracks(view, view).map((t) => [t.id, t.color]))

    expect(colors).toMatchObject({
      seismic: 'var(--color-seismic)',
      synthetic: 'var(--color-synthetic)',
      dt: 'var(--color-log-sonic)',
    })
  })

  it('shows rounded scale limits for logs and none for wiggles', () => {
    const tracks = buildTracks(view, view)

    expect(tracks[0]!.limits).toEqual([394, 412])
    expect(tracks.find((track) => track.id === 'seismic')!.limits).toBeNull()
  })

  it('draws the change being tested dashed over the synthetic', () => {
    const plain = buildTracks(view, view).find((track) => track.id === 'synthetic')!
    const tested = buildTracks(view, view, view).find((track) => track.id === 'synthetic')!

    expect(plain.curves.some((curve) => curve.dashed)).toBe(false)
    expect(tested.curves.filter((curve) => curve.dashed)).toHaveLength(WIGGLE_TRACES)
    const [template] = toTemplate(tested, 'id', false, { width: 200, height: 300 }) as {
      components: { curves: { curve_stroke_dasharray: string[] }[] }[]
    }[]
    expect(template!.components[0]!.curves[0]!.curve_stroke_dasharray).toContain('5 3')
  })
})
