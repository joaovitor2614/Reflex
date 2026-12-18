import type { Goal, Metrics, TieView } from '@/typings/tie'

export const metrics: Metrics = {
  correlation: 0.42,
  lag_ms: 12,
  phase_deg: 5,
  velocity_change_pct: 0,
}

export const goal: Goal = {
  target_correlation: 0.8,
  target_lag_ms: 4,
  max_iterations: 15,
  max_stalled: 3,
}

export const view: TieView = {
  time_ms: [0, 4, 8, 12, 16, 20],
  dt: [null, 400, 410, 405, 395, null],
  rhob: [null, 2.2, 2.3, 2.25, 2.4, null],
  ai: [null, 5500, 5600, 5550, 6000, null],
  seismic: [0, 0.5, -1, 2, -0.5, 0],
  synthetic: [0, 0.4, -0.8, 1.5, -0.4, 0],
  tdr: { md_m: [0, 10, 20], initial_twt_ms: [0, 8, 16], twt_ms: [4, 14, 22] },
  window_ms: [4, 16],
  tops: [],
  metrics,
}
