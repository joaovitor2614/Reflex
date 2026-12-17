/** The only module that talks to the backend. The Vite dev server proxies `/api`. */
import type {
  ChatMessage,
  ImportOptions,
  LlmStatus,
  RunEvent,
  RunRequest,
  TieView,
  UploadProgress,
  Wavelet,
  Well,
} from '@/typings/tie'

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

export const askChat = (runId: string, question: string, history: ChatMessage[]) =>
  request<{ reply: string }>(`/runs/${segment(runId)}/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, history }),
  })

export const listSeismic = () => request<{ id: string }[]>('/seismic')

export const getPreview = (selection: RunRequest) =>
  request<TieView>(`/preview?${new URLSearchParams({ ...selection })}`)

type OnProgress = (progress: UploadProgress) => void

/** fetch cannot report upload progress, so imports use XMLHttpRequest. */
function upload(
  method: 'POST' | 'PUT',
  path: string,
  body: XMLHttpRequestBodyInit,
  onProgress: OnProgress,
): Promise<{ id: string }> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest()
    xhr.open(method, `/api${path}`)
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) {
        onProgress({ phase: 'uploading', fraction: event.loaded / event.total })
      }
    }
    // The server still validates and indexes the file after the last byte.
    xhr.upload.onload = () => onProgress({ phase: 'processing', fraction: 1 })
    xhr.onerror = () => reject(new Error('The backend is not reachable. Start it and try again.'))
    xhr.onload = () => {
      let parsed: { id?: string; detail?: unknown } | null = null
      try {
        parsed = JSON.parse(xhr.responseText) as { id?: string; detail?: unknown }
      } catch {
        parsed = null
      }
      if (xhr.status >= 200 && xhr.status < 300 && parsed?.id) return resolve({ id: parsed.id })
      const detail = typeof parsed?.detail === 'string' ? parsed.detail : null
      reject(new Error(detail ?? `The upload failed with status ${xhr.status}.`))
    }
    xhr.send(body)
  })
}

function form(file: File, fields: Record<string, string | undefined> = {}): FormData {
  const body = new FormData()
  body.append('file', file)
  for (const [name, value] of Object.entries(fields))
    if (value !== undefined) body.append(name, value)
  return body
}

export const importWell = (file: File, { x, y }: ImportOptions, onProgress: OnProgress) =>
  upload('POST', '/wells', form(file, { x: x?.toString(), y: y?.toString() }), onProgress)

export const importSeismic = (file: File, onProgress: OnProgress) =>
  upload('PUT', `/seismic/${segment(file.name)}`, file, onProgress)

const layout = ({ delimiter, skipLines }: ImportOptions) => ({
  delimiter: delimiter ?? 'auto',
  skip_lines: String(skipLines ?? 0),
})

export const importWavelet = (file: File, options: ImportOptions, onProgress: OnProgress) =>
  upload('POST', '/wavelets', form(file, layout(options)), onProgress)

export const importCheckshot = (
  wellId: string,
  file: File,
  options: ImportOptions,
  onProgress: OnProgress,
) =>
  upload(
    'POST',
    `/wells/${segment(wellId)}/checkshots`,
    form(file, {
      owt: String(options.owt ?? false),
      tvdss: String(options.tvdss ?? false),
      ...layout(options),
    }),
    onProgress,
  )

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
