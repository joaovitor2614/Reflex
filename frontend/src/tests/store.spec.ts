import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import * as api from '@/api/tie'
import { useTieStore } from '@/stores/tie'
import { metrics, view } from '@/tests/fixtures'

describe('tie store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.restoreAllMocks()
  })

  it('follows the run events', () => {
    const tie = useTieStore()
    const better = { ...view, metrics: { ...metrics, correlation: 0.8 } }

    tie.handle({ type: 'started', view })
    tie.handle({
      type: 'iteration',
      number: 1,
      action: 'Time shift +12 ms',
      reason: 'lag',
      status: 'kept',
      message: '',
      metrics_before: metrics,
      metrics_after: better.metrics,
      view: better,
    })
    tie.handle({
      type: 'finished',
      status: 'finished',
      summary: 'Done.',
      metrics: better.metrics,
      view: better,
    })

    expect(tie.view?.metrics.correlation).toBe(0.8)
    expect(tie.initialView?.metrics.correlation).toBe(0.42)
    expect(tie.steps).toHaveLength(1)
    expect(tie.state).toBe('finished')
  })

  it('shows why a run could not start', async () => {
    vi.spyOn(api, 'createRun').mockRejectedValue(new Error('LM Studio is not reachable.'))
    const tie = useTieStore()

    await tie.run()

    expect(tie.state).toBe('failed')
    expect(tie.error).toBe('LM Studio is not reachable.')
  })
})
