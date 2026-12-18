import { describe, expect, it } from 'vitest'

import { describeOutcome, describeProposal } from '@/utils/agent'

describe('agent wording', () => {
  it('describes a choice the way its result will be named', () => {
    expect(describeProposal('apply_bulk_shift', { shift_ms: 24 })).toBe('Time shift +24 ms')
    expect(describeProposal('apply_bulk_shift', { shift_ms: -8 })).toBe('Time shift -8 ms')
    expect(describeProposal('apply_tie_point', { shift_ms: 8, time_ms: 640.4 })).toBe(
      'Stretch and squeeze +8 ms at 640 ms',
    )
    expect(describeProposal('rotate_phase', { degrees: 40 })).toBe('Phase rotation +40 degrees')
    expect(describeProposal('set_top', { well_ms: 2885, seismic_ms: 2889 })).toBe(
      'Top 2885 → 2889 ms',
    )
    expect(describeProposal('set_tie_range', { top_ms: 2100, bottom_ms: 2780 })).toBe(
      'Tie range 2100 to 2780 ms',
    )
    expect(describeProposal('mystery', {})).toBe('mystery')
  })

  it('says plainly when the goal was not reached', () => {
    expect(describeOutcome('target_met')).toEqual({ text: 'Goal met', tone: 'success' })
    for (const status of ['no_improvement', 'max_iterations', 'failed']) {
      const outcome = describeOutcome(status)
      expect(outcome.text).toContain('Goal not met')
      expect(outcome.tone).toBe('warning')
    }
  })
})
