import { computed, reactive, ref, shallowRef, watch } from 'vue'
import { defineStore } from 'pinia'

import * as api from '@/api/tie'
import { CHAT_HISTORY } from '@/constants/chat'
import type {
  ChatMessage,
  Goal,
  ImportKind,
  ImportOptions,
  LlmStatus,
  RunEvent,
  RunRequest,
  TieView,
  UploadProgress,
  Wavelet,
  Well,
} from '@/typings/tie'

export type Step = Extract<RunEvent, { type: 'iteration' | 'tool' | 'warning' | 'range' }>
export type RunState = 'idle' | 'running' | 'finished' | 'failed'

/** What the agent is doing right now. */
export type Live =
  | { phase: 'thinking' }
  | { phase: 'proposing'; name: string; reason: string; args: Record<string, unknown> }
  | { phase: 'testing'; label: string; reason: string }

export const useTieStore = defineStore('tie', () => {
  const wells = ref<string[]>([])
  const well = ref<Well | null>(null)
  const wavelets = ref<Wavelet[]>([])
  const seismic = ref<string[]>([])
  const llm = ref<LlmStatus | null>(null)
  const selection = reactive<RunRequest>({
    well_id: '',
    dt_curve: '',
    rhob_curve: '',
    checkshot_id: '',
    wavelet_id: '',
    seismic_id: '',
  })

  const runId = ref<string | null>(null)
  const state = ref<RunState>('idle')
  const steps = ref<Step[]>([])
  const view = shallowRef<TieView | null>(null)
  const initialView = shallowRef<TieView | null>(null)
  const summary = ref('')
  const live = ref<Live | null>(null)
  const candidate = shallowRef<TieView | null>(null)
  const goal = ref<Goal | null>(null)
  const progress = reactive({ iteration: 0, stalled: 0 })
  const outcome = ref('')
  /** The stretch the agent chose to tie. Null until it has chosen. */
  const range = ref<[number, number] | null>(null)
  const chat = ref<ChatMessage[]>([])
  const asking = ref(false)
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

  async function refreshLists(): Promise<void> {
    const [list, available, volumes] = await Promise.all([
      api.listWells(),
      api.listWavelets(),
      api.listSeismic(),
    ])
    wells.value = list.map((w) => w.id)
    wavelets.value = available
    seismic.value = volumes.map((v) => v.id)
    selection.wavelet_id ||= available[0]?.id ?? ''
    selection.seismic_id ||= seismic.value[0] ?? ''
  }

  async function load(): Promise<void> {
    await guard(async () => {
      llm.value = await api.getLlmStatus()
      await refreshLists()
      if (!selection.well_id && wells.value[0]) await selectWell(wells.value[0])
    })
  }

  /** Imports a file and selects what it created. Throws, so the dialog can show why it failed. */
  async function importFile(
    kind: ImportKind,
    file: File,
    options: ImportOptions,
    onProgress: (progress: UploadProgress) => void,
  ): Promise<void> {
    if (kind === 'checkshot') {
      const { id } = await api.importCheckshot(selection.well_id, file, options, onProgress)
      well.value = await api.getWell(selection.well_id)
      selection.checkshot_id = id
      return
    }
    if (kind === 'well') {
      const { id } = await api.importWell(file, options, onProgress)
      await refreshLists()
      await selectWell(id)
    } else if (kind === 'seismic') {
      const { id } = await api.importSeismic(file, onProgress)
      await refreshLists()
      selection.seismic_id = id
    } else {
      const { id } = await api.importWavelet(file, options, onProgress)
      await refreshLists()
      selection.wavelet_id = id
    }
  }

  // Showing the logs and the first synthetic needs no run, only a complete selection.
  let previewCount = 0
  async function refreshPreview(): Promise<void> {
    if (!ready.value) return
    const current = ++previewCount
    try {
      const preview = await api.getPreview({ ...selection })
      if (current !== previewCount) return
      error.value = ''
      view.value = preview
      initialView.value = preview
    } catch (cause) {
      if (current !== previewCount) return
      error.value = cause instanceof Error ? cause.message : String(cause)
      view.value = null
      initialView.value = null
    }
  }

  /** Forgets the agent's work, keeping the selection. */
  function clearRun(): void {
    steps.value = []
    summary.value = ''
    runId.value = null
    live.value = null
    candidate.value = null
    goal.value = null
    outcome.value = ''
    range.value = null
    chat.value = []
    progress.iteration = 0
    progress.stalled = 0
  }

  watch(selection, () => {
    if (state.value === 'running') return
    previewCount++
    clearRun()
    state.value = 'idle'
    void refreshPreview()
  })

  /** Asks about the finished tie. The model only explains; nothing in the tie changes. */
  async function ask(question: string): Promise<void> {
    if (!runId.value || state.value !== 'finished' || asking.value) return
    const id = runId.value
    const history = chat.value.slice(-CHAT_HISTORY)
    chat.value.push({ role: 'user', content: question })
    asking.value = true
    try {
      const { reply } = await api.askChat(id, question, history)
      if (id === runId.value) chat.value.push({ role: 'assistant', content: reply })
    } catch (cause) {
      if (id === runId.value) error.value = cause instanceof Error ? cause.message : String(cause)
    } finally {
      asking.value = false
    }
  }

  function handle(event: RunEvent): void {
    switch (event.type) {
      case 'started':
        view.value = event.view
        initialView.value = event.view
        goal.value = event.goal
        break
      case 'thinking':
        live.value = { phase: 'thinking' }
        break
      case 'proposal':
        live.value = {
          phase: 'proposing',
          name: event.name,
          reason: event.reason,
          args: event.args,
        }
        break
      case 'candidate': {
        const reason = live.value?.phase === 'proposing' ? live.value.reason : ''
        candidate.value = event.view
        live.value = { phase: 'testing', label: event.label, reason }
        break
      }
      case 'range':
        // Metrics are measured in the range from here on, so it is the new baseline.
        range.value = [event.top_ms, event.bottom_ms]
        view.value = event.view
        initialView.value = event.view
        steps.value.push(event)
        live.value = null
        break
      case 'tool':
      case 'warning':
        steps.value.push(event)
        live.value = null
        break
      case 'iteration':
        steps.value.push(event)
        live.value = null
        candidate.value = null
        progress.iteration = event.number
        progress.stalled = event.stalled
        if (event.view) view.value = event.view
        break
      case 'finished':
        view.value = event.view
        summary.value = event.summary
        outcome.value = event.status
        live.value = null
        candidate.value = null
        state.value = 'finished'
        break
      case 'error':
        error.value = event.message
        live.value = null
        candidate.value = null
        state.value = 'failed'
        break
    }
  }

  async function run(): Promise<void> {
    close?.()
    clearRun()
    view.value = null
    initialView.value = null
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
    wells, well, wavelets, seismic, llm, selection, runId, state, steps, view, initialView, summary,
    live, candidate, goal, progress, outcome, range, chat, asking, ask, error, ready, load, selectWell, importFile, run, stop, handle,
  } // prettier-ignore
})
