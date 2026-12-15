import { defineStore } from 'pinia'
import { ref } from 'vue'
import { checkBackend } from '../api/health'

type Status = 'checking' | 'online' | 'unavailable'

export const useHealthStore = defineStore('health', () => {
  const status = ref<Status>('checking')

  async function refresh() {
    status.value = 'checking'
    try {
      await checkBackend()
      status.value = 'online'
    } catch {
      status.value = 'unavailable'
    }
  }

  return { status, refresh }
})
