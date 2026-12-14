import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'

import * as healthApi from '@/api/health'
import { useHealthStore } from '@/stores/health'

describe('health store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('sets status to ok when the backend answers ok', async () => {
    vi.spyOn(healthApi, 'fetchHealth').mockResolvedValue({ status: 'ok' })
    const store = useHealthStore()

    await store.check()

    expect(store.status).toBe('ok')
  })

  it('sets status to error when the request fails', async () => {
    vi.spyOn(healthApi, 'fetchHealth').mockRejectedValue(new Error('down'))
    const store = useHealthStore()

    await store.check()

    expect(store.status).toBe('error')
  })
})
