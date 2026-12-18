/** Words for what the agent is doing, in the user's terms rather than tool names. */

const signed = (value: unknown, digits = 0) => {
  const number = Number(value)
  return `${number > 0 ? '+' : ''}${number.toFixed(digits)}`
}

/** What a step looked for, once its tool has answered. */
export const toolLabels: Record<string, string> = {
  suggest_bulk_shift: 'Looked for a time shift',
  suggest_tie_points: 'Looked for stretch and squeeze points',
  suggest_tie_range: 'Looked for where the tie can be trusted',
}

/** The same wording the backend gives an applied change, so a proposal and its result match. */
export function describeProposal(name: string, args: Record<string, unknown>): string {
  switch (name) {
    case 'suggest_bulk_shift':
      return 'Looking for the best time shift'
    case 'suggest_tie_points':
      return 'Looking for stretch and squeeze points'
    case 'suggest_tie_range':
      return 'Looking for where the tie can be trusted'
    case 'set_tie_range':
      return `Tie range ${Number(args.top_ms).toFixed(0)} to ${Number(args.bottom_ms).toFixed(0)} ms`
    case 'set_top':
      return topLabel(Number(args.well_ms), Number(args.seismic_ms))
    case 'apply_bulk_shift':
      return `Time shift ${signed(args.shift_ms)} ms`
    case 'apply_tie_point':
      return `Stretch and squeeze ${signed(args.shift_ms)} ms at ${Number(args.time_ms).toFixed(0)} ms`
    case 'rotate_phase':
      return `Phase rotation ${signed(args.degrees)} degrees`
    case 'finish':
      return 'Finishing the tie'
    default:
      return name
  }
}

/** How a top is named, in the plot legend and in the step list. */
export const topLabel = (wellMs: number, seismicMs: number) =>
  `Top ${wellMs.toFixed(0)} → ${seismicMs.toFixed(0)} ms`

export interface Outcome {
  text: string
  tone: 'success' | 'warning' | 'neutral'
}

/** How a run ended. A goal that was not reached is said so (RF-05). */
export function describeOutcome(status: string): Outcome {
  switch (status) {
    case 'target_met':
      return { text: 'Goal met', tone: 'success' }
    case 'no_improvement':
      return { text: 'Goal not met: no further improvement', tone: 'warning' }
    case 'max_iterations':
      return { text: 'Goal not met: iteration limit reached', tone: 'warning' }
    case 'failed':
      return { text: 'Goal not met: the model gave no valid action', tone: 'warning' }
    case 'stopped':
      return { text: 'Stopped by you', tone: 'neutral' }
    default:
      return { text: 'Finished by the agent', tone: 'neutral' }
  }
}
