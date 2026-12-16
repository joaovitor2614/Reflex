/** The only module that talks to the backend. The Vite dev server proxies `/api`. */
import type { LlmStatus, RunEvent, RunRequest, Wavelet, Well } from '@/typings/tie'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(`/api${path}`, init)
  } catch {
    throw new Error('The backend is not reachable. Start it and try again.')
  }
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as { detail?: unknown } | null
    const detail = typeof body?.detail === 'string' ? body.detail : null
    throw new Error(detail ?? `The request failed with status ${response.status}.`)
  }
  return (await response.json()) as T
}

const segment = encodeURIComponent

export const listWells = () => request<{ id: string }[]>('/wells')
export const getWell = (id: string) => request<Well>(`/wells/${segment(id)}`)
export const listWavelets = () => request<Wavelet[]>('/wavelets')
export const getLlmStatus = () => request<LlmStatus>('/llm/status')

export function uploadCheckshot(wellId: string, file: File) {
  const body = new FormData()
  body.append('file', file)
  return request<{ id: string }>(`/wells/${segment(wellId)}/checkshots`, { method: 'POST', body })
}

export const createRun = (run: RunRequest) =>
  request<{ id: string }>('/runs', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(run),
  })

export const stopRun = (id: string) =>
  request<{ id: string }>(`/runs/${segment(id)}/stop`, { method: 'POST' })

export const exportUrl = (runId: string, name: string) =>
  `/api/runs/${segment(runId)}/exports/${segment(name)}`

/** Streams a run. Returns a function that closes the stream. */
export function openRunEvents(
  runId: string,
  onEvent: (event: RunEvent) => void,
  onClose: (lost: boolean) => void,
): () => void {
  const source = new EventSource(`/api/runs/${segment(runId)}/events`)
  source.onmessage = (message) => onEvent(JSON.parse(message.data as string) as RunEvent)
  source.addEventListener('end', () => {
    source.close()
    onClose(false)
  })
  source.onerror = () => {
    // EventSource retries by itself unless the server refused the stream.
    if (source.readyState === EventSource.CLOSED) onClose(true)
  }
  return () => source.close()
}
