import { ref } from 'vue'
import { defineStore } from 'pinia'

import { fetchHealth } from '@/api/health'

export type BackendStatus = 'idle' | 'loading' | 'ok' | 'error'

export const useHealthStore = defineStore('health', () => {
  const status = ref<BackendStatus>('idle')

  async function check(): Promise<void> {
    status.value = 'loading'
    try {
      const response = await fetchHealth()
      status.value = response.status === 'ok' ? 'ok' : 'error'
    } catch {
      status.value = 'error'
    }
  }

  return { status, check }
})
