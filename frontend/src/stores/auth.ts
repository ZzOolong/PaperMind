import { defineStore } from 'pinia'
import { ref } from 'vue'
import { getCurrentUser, loginAccount, registerAccount } from '../api/auth'
import type { Credentials, User } from '../api/auth'
import { ApiError } from '../api/client'
import { accessToken, hasExpired, setAccessToken } from '../auth/token'

export const useAuthStore = defineStore('auth', () => {
  const user = ref<User | null>(null)
  const restoreError = ref('')
  let renewal: Promise<boolean> | undefined

  function signOut() {
    setAccessToken(null)
    user.value = null
    restoreError.value = ''
  }

  async function restore(): Promise<boolean> {
    const token = accessToken()
    if (!token) return false
    if (hasExpired(token)) {
      signOut()
      return false
    }
    if (user.value) return true

    renewal ??= getCurrentUser()
      .then((currentUser) => {
        if (accessToken() !== token) return false
        user.value = currentUser
        restoreError.value = ''
        return true
      })
      .catch((error: unknown) => {
        if (accessToken() !== token) return false
        if (error instanceof ApiError && error.status === 401) signOut()
        else restoreError.value = '无法恢复会话，请检查后端连接后重试。'
        return false
      })
      .finally(() => { renewal = undefined })
    return renewal
  }

  async function signIn(credentials: Credentials) {
    const token = await loginAccount(credentials)
    setAccessToken(token)
    restoreError.value = ''
    try {
      const currentUser = await getCurrentUser()
      if (accessToken() !== token) throw new ApiError('会话已结束，请重新登录。')
      user.value = currentUser
    } catch (error) {
      if (accessToken() === token) signOut()
      throw error
    }
  }

  return { user, restoreError, restore, signIn, signOut, register: registerAccount }
})
