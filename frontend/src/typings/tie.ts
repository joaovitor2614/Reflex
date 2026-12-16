export interface Metrics {
  correlation: number
  lag_ms: number
  phase_deg: number
  nrms: number
  velocity_change_pct: number
}

export interface TdrCurve {
  md_m: number[]
  initial_twt_ms: number[]
  twt_ms: number[]
}

/** One version of the tie, sampled on the seismic time axis. Logs are null outside their range. */
export interface TieView {
  time_ms: number[]
  dt: (number | null)[]
  rhob: (number | null)[]
  ai: (number | null)[]
  seismic: number[]
  synthetic: number[]
  tdr: TdrCurve
  window_ms: [number, number]
  metrics: Metrics
}

export type StepStatus = 'kept' | 'reverted' | 'blocked'

export type RunEvent =
  | { type: 'started'; view: TieView }
  | { type: 'tool'; name: string; reason: string; result: Record<string, unknown> }
  | {
      type: 'iteration'
      number: number
      action: string
      reason: string
      status: StepStatus
      message: string
      metrics_before: Metrics
      metrics_after: Metrics
      view: TieView | null
    }
  | { type: 'warning'; message: string }
  | { type: 'finished'; status: string; summary: string; metrics: Metrics; view: TieView }
  | { type: 'error'; message: string }

export interface Well {
  id: string
  dt_curves: string[]
  rhob_curves: string[]
  checkshots: string[]
}

export interface Wavelet {
  id: string
  name: string
  time_ms: number[]
  samples: number[]
}

export interface LlmStatus {
  ready: boolean
  model: string | null
  message: string
}

export interface RunRequest {
  well_id: string
  dt_curve: string
  rhob_curve: string
  checkshot_id: string
  wavelet_id: string
}
