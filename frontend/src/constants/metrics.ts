import type { Metrics } from '@/typings/tie'

/** How each metric of a tie is named and formatted. */
export const METRICS: { key: keyof Metrics; label: string; digits: number; unit: string }[] = [
  { key: 'correlation', label: 'Correlation', digits: 3, unit: '' },
  { key: 'lag_ms', label: 'Lag', digits: 0, unit: ' ms' },
  { key: 'phase_deg', label: 'Residual phase', digits: 0, unit: '°' },
  { key: 'velocity_change_pct', label: 'Velocity change', digits: 1, unit: '%' },
  { key: 'nrms', label: 'NRMS', digits: 0, unit: '%' },
]
