import { afterEach, describe, expect, it, vi } from 'vitest'

import { importCheckshot, importWavelet, importSeismic } from '@/api/tie'
import type { UploadProgress } from '@/typings/tie'

class FakeXhr {
  static last: FakeXhr
  upload: Record<string, ((event?: unknown) => void) | null> = { onprogress: null, onload: null }
  onload: (() => void) | null = null
  onerror: (() => void) | null = null
  status = 0
  responseText = ''
  method = ''
  url = ''
  body: unknown = null

  constructor() {
    FakeXhr.last = this
  }

  open(method: string, url: string) {
    this.method = method
    this.url = url
  }

  send(body: unknown) {
    this.body = body
  }

  finish(status: number, responseText: string) {
    this.status = status
    this.responseText = responseText
    this.onload?.()
  }
}

describe('uploads', () => {
  afterEach(() => vi.unstubAllGlobals())

  it('streams the file as the body and reports upload then processing', async () => {
    vi.stubGlobal('XMLHttpRequest', FakeXhr)
    const seen: UploadProgress[] = []
    const file = new File(['x'], 'my volume.sgy')

    const result = importSeismic(file, (progress) => seen.push(progress))
    FakeXhr.last.upload.onprogress?.({ lengthComputable: true, loaded: 25, total: 100 })
    FakeXhr.last.upload.onload?.()
    FakeXhr.last.finish(201, '{"id":"my_volume"}')

    await expect(result).resolves.toEqual({ id: 'my_volume' })
    expect(FakeXhr.last.method).toBe('PUT')
    expect(FakeXhr.last.url).toBe('/api/seismic/my%20volume.sgy')
    expect(FakeXhr.last.body).toBe(file)
    expect(seen).toEqual([
      { phase: 'uploading', fraction: 0.25 },
      { phase: 'processing', fraction: 1 },
    ])
  })

  it('rejects with the reason the server gives', async () => {
    vi.stubGlobal('XMLHttpRequest', FakeXhr)

    const result = importSeismic(new File(['x'], 'a.sgy'), () => {})
    FakeXhr.last.finish(413, '{"detail":"The seismic volume is larger than 2 GB."}')

    await expect(result).rejects.toThrow('The seismic volume is larger than 2 GB.')
  })

  it('sends the delimiter and the lines to skip with a wavelet, and defaults them', async () => {
    vi.stubGlobal('XMLHttpRequest', FakeXhr)

    void importWavelet(new File(['x'], 'w.txt'), { delimiter: 'semicolon', skipLines: 2 }, () => {})
    const chosen = FakeXhr.last.body as FormData
    void importWavelet(new File(['x'], 'w.txt'), {}, () => {})
    const defaults = FakeXhr.last.body as FormData

    expect([chosen.get('delimiter'), chosen.get('skip_lines')]).toEqual(['semicolon', '2'])
    expect([defaults.get('delimiter'), defaults.get('skip_lines')]).toEqual(['auto', '0'])
  })

  it('sends the same layout with a checkshot, next to its own options', () => {
    vi.stubGlobal('XMLHttpRequest', FakeXhr)

    void importCheckshot('W 1', new File(['x'], 't.txt'), { owt: true, delimiter: 'tab' }, () => {})
    const body = FakeXhr.last.body as FormData

    expect(FakeXhr.last.url).toBe('/api/wells/W%201/checkshots')
    expect([body.get('owt'), body.get('delimiter'), body.get('skip_lines')]).toEqual([
      'true',
      'tab',
      '0',
    ])
  })
})
