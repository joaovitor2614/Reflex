export interface Metrics {
  correlation: number
  lag_ms: number
  phase_deg: number
  velocity_change_pct: number
}

export interface TdrCurve {
  md_m: number[]
  initial_twt_ms: number[]
  twt_ms: number[]
}

/** A control point: the event at `well_ms` on the synthetic belongs at `seismic_ms`. */
export interface TopView {
  well_ms: number
  seismic_ms: number
  /** The agent step that set it; picks its color. */
  iteration: number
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
  tops: TopView[]
  metrics: Metrics
}

export type StepStatus = 'kept' | 'reverted' | 'blocked'

export interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
}

export interface Goal {
  target_correlation: number
  target_lag_ms: number
  max_iterations: number
  max_stalled: number
}

export type RunEvent =
  | { type: 'started'; view: TieView; goal: Goal }
  | { type: 'thinking'; turn: number }
  | {
      type: 'range'
      top_ms: number
      bottom_ms: number
      reason: string
      metrics: Metrics
      view: TieView
    }
  | { type: 'proposal'; name: string; reason: string; args: Record<string, unknown> }
  | { type: 'candidate'; label: string; view: TieView }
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
      top: TopView | null
      stalled: number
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
  seismic_id: string
}

export type ImportKind = 'well' | 'seismic' | 'checkshot' | 'wavelet'

export type Delimiter = 'auto' | 'tab' | 'space' | 'comma' | 'semicolon'

export interface ImportOptions {
  x?: number
  y?: number
  /** The checkshot time is one-way. */
  owt?: boolean
  /** The checkshot depth is TVDSS. */
  tvdss?: boolean
  /** Text files only: how the columns are separated. */
  delimiter?: Delimiter
  /** Text files only: lines at the top to ignore. */
  skipLines?: number
}

export interface UploadProgress {
  phase: 'uploading' | 'processing'
  fraction: number
}
