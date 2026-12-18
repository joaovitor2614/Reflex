import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'

import * as api from '@/api/tie'
import { useTieStore } from '@/stores/tie'
import { goal, metrics, view } from '@/tests/fixtures'

describe('tie store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.restoreAllMocks()
  })

  it('follows the run events', () => {
    const tie = useTieStore()
    const better = { ...view, metrics: { ...metrics, correlation: 0.8 } }

    tie.handle({ type: 'started', view, goal })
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
      top: null,
      stalled: 0,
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

  it('follows what the agent is doing, from its choice to its decision', () => {
    const tie = useTieStore()
    const tested = { ...view, metrics: { ...metrics, correlation: 0.6 } }

    tie.handle({ type: 'started', view, goal })
    expect(tie.goal).toEqual(goal)

    tie.handle({ type: 'thinking', turn: 1 })
    expect(tie.live).toEqual({ phase: 'thinking' })

    tie.handle({
      type: 'proposal',
      name: 'apply_bulk_shift',
      reason: 'lag',
      args: { shift_ms: 12 },
    })
    expect(tie.live).toMatchObject({ phase: 'proposing', reason: 'lag' })

    tie.handle({ type: 'candidate', label: 'Time shift +12 ms', view: tested })
    expect(tie.live).toEqual({ phase: 'testing', label: 'Time shift +12 ms', reason: 'lag' })
    expect(tie.candidate).toEqual(tested)
    expect(tie.view).toEqual(view) // the tie itself does not change until it is kept

    tie.handle({
      type: 'iteration',
      number: 1,
      action: 'Time shift +12 ms',
      reason: 'lag',
      status: 'reverted',
      message: '',
      metrics_before: metrics,
      metrics_after: metrics,
      view: null,
      top: null,
      stalled: 1,
    })
    expect(tie.live).toBeNull()
    expect(tie.candidate).toBeNull()
    expect(tie.progress).toEqual({ iteration: 1, stalled: 1 })
  })

  it('takes the chosen range as the new baseline and forgets it with the run', async () => {
    vi.spyOn(api, 'getPreview').mockResolvedValue(view)
    const tie = useTieStore()
    const inRange = { ...view, window_ms: [6, 14] as [number, number] }
    tie.handle({ type: 'started', view, goal })

    tie.handle({
      type: 'range',
      top_ms: 6,
      bottom_ms: 14,
      reason: 'Clean logs.',
      metrics,
      view: inRange,
    })

    expect(tie.range).toEqual([6, 14])
    expect(tie.view).toEqual(inRange)
    expect(tie.initialView).toEqual(inRange)
    expect(tie.steps.map((s) => s.type)).toEqual(['range'])

    tie.handle({ type: 'finished', status: 'finished', summary: '', metrics, view: inRange })
    tie.selection.wavelet_id = 'other'
    await flushPromises()
    expect(tie.range).toBeNull()
    expect(tie.steps).toEqual([])
  })

  it('remembers how a run ended', () => {
    const tie = useTieStore()

    tie.handle({ type: 'started', view, goal })
    tie.handle({ type: 'finished', status: 'no_improvement', summary: 'Stuck.', metrics, view })

    expect(tie.outcome).toBe('no_improvement')
  })

  describe('preview', () => {
    const complete = {
      well_id: 'W',
      dt_curve: 'DT',
      rhob_curve: 'RHOB',
      checkshot_id: 'c',
      wavelet_id: 'w',
      seismic_id: 's',
    }

    it('shows the tie as soon as the selection is complete', async () => {
      const preview = vi.spyOn(api, 'getPreview').mockResolvedValue(view)
      const tie = useTieStore()

      Object.assign(tie.selection, { ...complete, seismic_id: '' })
      await flushPromises()
      expect(preview).not.toHaveBeenCalled()

      tie.selection.seismic_id = 's'
      await flushPromises()

      expect(preview).toHaveBeenCalledWith(complete)
      expect(tie.view).toEqual(view)
      expect(tie.initialView).toEqual(view)
    })

    it('keeps only the answer to the latest selection', async () => {
      const answers: ((value: typeof view) => void)[] = []
      vi.spyOn(api, 'getPreview').mockImplementation(
        () => new Promise((resolve) => answers.push(resolve)),
      )
      const tie = useTieStore()
      Object.assign(tie.selection, complete)
      await flushPromises()
      tie.selection.wavelet_id = 'other'
      await flushPromises()

      const second = { ...view, window_ms: [1, 2] as [number, number] }
      answers[1]!(second)
      answers[0]!(view)
      await flushPromises()

      expect(tie.view).toEqual(second)
    })

    it('says why the preview is not possible', async () => {
      vi.spyOn(api, 'getPreview').mockRejectedValue(new Error('The well is outside the volume.'))
      const tie = useTieStore()

      Object.assign(tie.selection, complete)
      await flushPromises()

      expect(tie.error).toBe('The well is outside the volume.')
      expect(tie.view).toBeNull()
    })

    it('starts a new tie when the selection changes after a run', async () => {
      vi.spyOn(api, 'getPreview').mockResolvedValue(view)
      const tie = useTieStore()
      Object.assign(tie.selection, complete)
      await flushPromises()
      tie.handle({ type: 'finished', status: 'finished', summary: 'Done.', metrics, view })
      expect(tie.state).toBe('finished')

      tie.selection.wavelet_id = 'other'

      await flushPromises()
      expect(tie.state).toBe('idle')
      expect(tie.summary).toBe('')
    })
  })

  describe('import', () => {
    it('selects the volume it created', async () => {
      vi.spyOn(api, 'importSeismic').mockResolvedValue({ id: 'new' })
      vi.spyOn(api, 'listWells').mockResolvedValue([])
      vi.spyOn(api, 'listWavelets').mockResolvedValue([])
      vi.spyOn(api, 'listSeismic').mockResolvedValue([{ id: 'old' }, { id: 'new' }])
      const tie = useTieStore()

      await tie.importFile('seismic', new File(['x'], 'new.sgy'), {}, () => {})

      expect(tie.seismic).toEqual(['old', 'new'])
      expect(tie.selection.seismic_id).toBe('new')
    })

    it('sends the checkshot of the selected well with its options', async () => {
      const send = vi.spyOn(api, 'importCheckshot').mockResolvedValue({ id: 'tdr' })
      vi.spyOn(api, 'getWell').mockResolvedValue({
        id: 'W',
        dt_curves: [],
        rhob_curves: [],
        checkshots: ['tdr'],
      })
      const tie = useTieStore()
      tie.selection.well_id = 'W'
      const file = new File(['x'], 'tdr.las')

      await tie.importFile('checkshot', file, { owt: true }, () => {})

      expect(send).toHaveBeenCalledWith('W', file, { owt: true }, expect.any(Function))
      expect(tie.selection.checkshot_id).toBe('tdr')
    })

    it('lets the dialog show why an import failed', async () => {
      vi.spyOn(api, 'importWavelet').mockRejectedValue(new Error('Line 2: expected two numbers.'))
      const tie = useTieStore()

      await expect(
        tie.importFile('wavelet', new File(['x'], 'w.txt'), {}, () => {}),
      ).rejects.toThrow('Line 2')
    })
  })

  describe('chat', () => {
    function finished() {
      const tie = useTieStore()
      tie.runId = 'run1'
      tie.handle({ type: 'finished', status: 'target_met', summary: 'Done.', metrics, view })
      return tie
    }

    it('sends the question with the earlier conversation and keeps the reply', async () => {
      const ask = vi.spyOn(api, 'askChat').mockResolvedValue({ reply: 'Because it lagged.' })
      const tie = finished()
      tie.chat = [
        { role: 'user', content: 'Hi' },
        { role: 'assistant', content: 'Hello' },
      ]

      await tie.ask('Why shift?')

      expect(ask).toHaveBeenCalledWith('run1', 'Why shift?', [
        { role: 'user', content: 'Hi' },
        { role: 'assistant', content: 'Hello' },
      ])
      expect(tie.chat.at(-2)).toEqual({ role: 'user', content: 'Why shift?' })
      expect(tie.chat.at(-1)).toEqual({ role: 'assistant', content: 'Because it lagged.' })
      expect(tie.asking).toBe(false)
    })

    it('does nothing before the tie has finished', async () => {
      const ask = vi.spyOn(api, 'askChat')
      const tie = useTieStore()
      tie.runId = 'run1'

      await tie.ask('Why?')

      expect(ask).not.toHaveBeenCalled()
      expect(tie.chat).toEqual([])
    })

    it('shows why the model could not answer, and can be asked again', async () => {
      vi.spyOn(api, 'askChat').mockRejectedValue(new Error('Check LM Studio.'))
      const tie = finished()

      await tie.ask('Why?')

      expect(tie.error).toBe('Check LM Studio.')
      expect(tie.asking).toBe(false)
    })
  })
})
