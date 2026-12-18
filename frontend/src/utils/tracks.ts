/** Builds wellioviz templates. Every track shares the same vertical two-way time axis. */
import { scaleLinear } from 'd3'

import { AXIS_WIDTH, TRACK_MARGIN, WIGGLE_GAIN, WIGGLE_TRACES } from '@/constants/plot'
import type { TieView } from '@/typings/tie'

export type Row = Record<string, number>

export interface Curve {
  name: string
  color: string
  dashed?: boolean
}

export interface Fill {
  from: string
  to: string
  color: string
}

export interface Track {
  id: string
  title: string
  /** The color of its line, also used for its name. */
  color: string
  /** Share of the plot width, relative to the other tracks. */
  weight: number
  data: Row[]
  curves: Curve[]
  fills: Fill[]
  domain: [number, number]
  /** First and last time of the data, which the vertical axis spans. */
  timeExtent: [number, number]
  /** Scale ends shown in the header. Null where the scale has no unit (wiggles). */
  limits: [number, number] | null
}

const TIME = 'TWT'
/** The change being tested is drawn dashed, in a color of its own. */
const CANDIDATE_COLOR = 'var(--color-residual)'

/** Samples where every log exists, so all tracks cover exactly the same times. */
export function loggedSamples(view: TieView): number[] {
  return view.time_ms
    .map((_, index) => index)
    .filter((i) => view.dt[i] != null && view.rhob[i] != null && view.ai[i] != null)
}

function extent(values: number[]): [number, number] {
  const low = Math.min(...values)
  const high = Math.max(...values)
  const pad = (high - low) * 0.05 || 1
  return scaleLinear()
    .domain([low - pad, high + pad])
    .nice()
    .domain() as [number, number]
}

function lineTrack(
  id: string,
  title: string,
  weight: number,
  times: number[],
  series: { name: string; color: string; values: number[] }[],
): Track {
  const domain = extent(series.flatMap((s) => s.values))
  return {
    id,
    title,
    color: series[0]!.color,
    weight,
    data: times.map((time, row) => {
      const entry: Row = { [TIME]: time }
      for (const s of series) entry[s.name] = s.values[row]!
      return entry
    }),
    curves: series.map(({ name, color }) => ({ name, color })),
    fills: [],
    domain,
    timeExtent: [times[0]!, times[times.length - 1]!],
    limits: domain,
  }
}

/** The same trace repeated side by side. With `fill`, positive lobes are filled. */
export function wiggleTrack(
  id: string,
  title: string,
  weight: number,
  times: number[],
  amplitude: number[],
  color: string,
  fill: boolean,
  peak: number,
  candidate?: number[],
): Track {
  const scaled = amplitude.map((a) => (a / peak) * WIGGLE_GAIN)
  const tested = candidate?.map((a) => (a / peak) * WIGGLE_GAIN)
  const traces = Array.from({ length: WIGGLE_TRACES }, (_, k) => k)
  return {
    id,
    title,
    color,
    weight,
    data: times.map((time, row) => {
      const entry: Row = { [TIME]: time }
      for (const k of traces) {
        entry[`trace${k}`] = k + scaled[row]!
        entry[`base${k}`] = k
        entry[`lobe${k}`] = k + Math.max(scaled[row]!, 0)
        if (tested) entry[`test${k}`] = k + tested[row]!
      }
      return entry
    }),
    curves: traces.flatMap((k) => [
      { name: `trace${k}`, color },
      { name: `base${k}`, color: 'none' },
      { name: `lobe${k}`, color: 'none' },
      ...(tested ? [{ name: `test${k}`, color: CANDIDATE_COLOR, dashed: true }] : []),
    ]),
    fills: fill ? traces.map((k) => ({ from: `lobe${k}`, to: `base${k}`, color })) : [],
    domain: [-1, WIGGLE_TRACES],
    timeExtent: [times[0]!, times[times.length - 1]!],
    limits: null,
  }
}

/** How much the time of each depth moved from the initial TDR, against current time. */
export function timeChange(view: TieView, time: number): number {
  const { twt_ms: now, initial_twt_ms: initial } = view.tdr
  const next = now.findIndex((t) => t >= time)
  if (next <= 0) return next === 0 ? now[0]! - initial[0]! : now.at(-1)! - initial.at(-1)!
  const weight = (time - now[next - 1]!) / (now[next]! - now[next - 1]!)
  const before = now[next - 1]! - initial[next - 1]!
  return before + weight * (now[next]! - initial[next]! - before)
}

export function buildTracks(
  view: TieView,
  initial: TieView,
  candidate: TieView | null = null,
): Track[] {
  const samples = loggedSamples(view)
  const times = samples.map((i) => view.time_ms[i]!)
  const pick = (values: (number | null)[]) => samples.map((i) => values[i]!)
  const byTime = new Map(initial.time_ms.map((t, i) => [t, initial.synthetic[i]!]))
  const first = times.map((t) => byTime.get(t) ?? 0)
  const tested =
    candidate && candidate.time_ms.length === view.time_ms.length
      ? pick(candidate.synthetic)
      : undefined
  const peak = Math.max(...pick(view.seismic).map(Math.abs), 1e-6)

  return [
    lineTrack('dt', 'DT (us/m)', 110, times, [
      { name: 'DT', color: 'var(--color-log-sonic)', values: pick(view.dt) },
    ]),
    lineTrack('rhob', 'RHOB (g/cm3)', 100, times, [
      { name: 'RHOB', color: 'var(--color-log-density)', values: pick(view.rhob) },
    ]),
    lineTrack('ai', 'Impedance', 100, times, [
      { name: 'AI', color: 'var(--color-log-impedance)', values: pick(view.ai) },
    ]),
    wiggleTrack(
      'seismic',
      'Seismic',
      190,
      times,
      pick(view.seismic),
      'var(--color-seismic)',
      true,
      peak,
    ),
    wiggleTrack(
      'synthetic',
      'Synthetic',
      190,
      times,
      pick(view.synthetic),
      'var(--color-synthetic)',
      false,
      peak,
      tested,
    ),
    wiggleTrack(
      'initial',
      'Initial synthetic',
      190,
      times,
      first,
      'var(--color-text-muted)',
      false,
      peak,
    ),
    lineTrack('tdr', 'TDR change (ms)', 110, times, [
      {
        name: 'CHANGE',
        color: 'var(--color-residual)',
        values: times.map((t) => timeChange(view, t)),
      },
    ]),
  ]
}

/** The template `wellioviz.curveBox` expects. */
export function toTemplate(
  track: Track,
  elementId: string,
  showAxis: boolean,
  { width, height }: { width: number; height: number },
): unknown[] {
  const margin = { ...TRACK_MARGIN, left: showAxis ? AXIS_WIDTH : TRACK_MARGIN.left }
  const names = track.curves.map((c) => c.name)
  return [
    {
      curve_box: {
        div_id: elementId,
        show_title: 'no',
        title: { text: '' },
        width,
        height,
        margin,
        // 'no' makes wellioviz 0.0.34 throw after drawing, so its header is drawn and hidden.
        header_sep_svg_or_not: 'yes',
        svg_header_height: '0',
        gridlines: 'no',
        grouped_or_independent_x_scales: 'grouped',
        mouseover_yes_or_no: 'no',
      },
      components: [
        {
          curves: [
            {
              data: track.data,
              curve_names: names,
              curve_colors: track.curves.map((c) => c.color),
              curve_stroke_dasharray: track.curves.map((c) => (c.dashed ? '5 3' : '0')),
              stroke_width: names.map(() => 1.2),
              stroke_linecap: names.map(() => 'round'),
              curve_units: names.map(() => ''),
              depth_curve_name: TIME,
              depth_type_string: '',
              depth_units_string: ['ms'],
              min_depth: 'autocalculate',
              max_depth: 'autocalculate',
              scale_linear_log_or_yours: {
                yours: scaleLinear()
                  .domain(track.domain)
                  .range([margin.left, width - margin.right]),
              },
              fill: track.fills.map((f) => ({
                fill: 'yes',
                curve_name: f.from,
                curve2: f.to,
                fill_direction: 'between',
                cutoffs: [-1e9],
                fill_colors: [f.color],
              })),
            },
          ],
          lines: [],
          rectangles: [],
        },
      ],
    },
  ]
}
