import { computed, reactive, ref, shallowRef } from 'vue'
import { defineStore } from 'pinia'

import * as api from '@/api/tie'
import type { LlmStatus, RunEvent, RunRequest, TieView, Wavelet, Well } from '@/typings/tie'

export type Step = Extract<RunEvent, { type: 'iteration' | 'tool' | 'warning' }>
export type RunState = 'idle' | 'running' | 'finished' | 'failed'

export const useTieStore = defineStore('tie', () => {
  const wells = ref<string[]>([])
  const well = ref<Well | null>(null)
  const wavelets = ref<Wavelet[]>([])
  const llm = ref<LlmStatus | null>(null)
  const selection = reactive<RunRequest>({
    well_id: '',
    dt_curve: '',
    rhob_curve: '',
    checkshot_id: '',
    wavelet_id: '',
  })

  const runId = ref<string | null>(null)
  const state = ref<RunState>('idle')
  const steps = ref<Step[]>([])
  const view = shallowRef<TieView | null>(null)
  const initialView = shallowRef<TieView | null>(null)
  const summary = ref('')
  const error = ref('')
  let close: (() => void) | null = null

  const ready = computed(
    () => state.value !== 'running' && Object.values(selection).every((value) => value !== ''),
  )

  async function guard(action: () => Promise<void>): Promise<void> {
    error.value = ''
    try {
      await action()
    } catch (cause) {
      error.value = cause instanceof Error ? cause.message : String(cause)
    }
  }

  async function selectWell(id: string): Promise<void> {
    selection.well_id = id
    await guard(async () => {
      const detail = await api.getWell(id)
      well.value = detail
      selection.dt_curve = detail.dt_curves[0] ?? ''
      selection.rhob_curve = detail.rhob_curves[0] ?? ''
      selection.checkshot_id = detail.checkshots[0] ?? ''
    })
  }

  async function load(): Promise<void> {
    await guard(async () => {
      const [list, available, status] = await Promise.all([
        api.listWells(),
        api.listWavelets(),
        api.getLlmStatus(),
      ])
      wells.value = list.map((w) => w.id)
      wavelets.value = available
      llm.value = status
      selection.wavelet_id ||= available[0]?.id ?? ''
      if (!selection.well_id && wells.value[0]) await selectWell(wells.value[0])
    })
  }

  async function importCheckshot(file: File): Promise<void> {
    await guard(async () => {
      const { id } = await api.uploadCheckshot(selection.well_id, file)
      well.value = await api.getWell(selection.well_id)
      selection.checkshot_id = id
    })
  }

  function handle(event: RunEvent): void {
    switch (event.type) {
      case 'started':
        view.value = event.view
        initialView.value = event.view
        break
      case 'tool':
      case 'warning':
        steps.value.push(event)
        break
      case 'iteration':
        steps.value.push(event)
        if (event.view) view.value = event.view
        break
      case 'finished':
        view.value = event.view
        summary.value = event.summary
        state.value = 'finished'
        break
      case 'error':
        error.value = event.message
        state.value = 'failed'
        break
    }
  }

  async function run(): Promise<void> {
    close?.()
    steps.value = []
    view.value = null
    initialView.value = null
    summary.value = ''
    runId.value = null
    state.value = 'running'
    await guard(async () => {
      const { id } = await api.createRun({ ...selection })
      runId.value = id
      close = api.openRunEvents(id, handle, (lost) => {
        if (!lost || state.value !== 'running') return
        error.value = 'The connection to the run was lost.'
        state.value = 'failed'
      })
    })
    if (!runId.value) state.value = 'failed'
  }

  async function stop(): Promise<void> {
    const id = runId.value
    if (id) await guard(async () => void (await api.stopRun(id)))
  }

  return {
    wells, well, wavelets, llm, selection, runId, state, steps, view, initialView, summary, error,
    ready, load, selectWell, importCheckshot, run, stop, handle,
  } // prettier-ignore
})
