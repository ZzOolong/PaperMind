import { createPinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory } from 'vue-router'
import { getCurrentUser, loginAccount, registerAccount } from '../api/auth'
import { ApiError } from '../api/client'
import { accessToken, setAccessToken } from '../auth/token'
import { useAuthStore } from '../stores/auth'
import { createAppRouter, resolveLoginRedirect } from './index'

vi.mock('../api/auth', () => ({
  getCurrentUser: vi.fn(),
  loginAccount: vi.fn(),
  registerAccount: vi.fn(),
}))

// These tests exercise routing and session state, independently of view rendering.
vi.mock('../views/LoginView.vue', () => ({ default: { render: () => null } }))
vi.mock('../views/StatusView.vue', () => ({ default: { render: () => null } }))

const account = { id: 7, email: 'reader@example.com' }
const credentials = { email: account.email, password: 'only-a-test-password' }

function createSession() {
  const pinia = createPinia()
  return { router: createAppRouter(pinia, createMemoryHistory()), auth: useAuthStore(pinia) }
}

beforeEach(() => {
  setAccessToken(null)
  vi.resetAllMocks()
})

describe('workspace navigation', () => {
  it('redirects an anonymous deep link to login and preserves the destination', async () => {
    const { router } = createSession()
    await router.push('/library')
    expect(router.currentRoute.value.name).toBe('login')
    expect(router.currentRoute.value.query.redirect).toBe('/library')
    await router.push('/status')
    expect(router.currentRoute.value.name).toBe('status')
  })

  it('registers through the account API without creating a local session', async () => {
    vi.mocked(registerAccount).mockResolvedValue(account)
    const { auth } = createSession()
    await expect(auth.register(credentials)).resolves.toEqual(account)
    expect(registerAccount).toHaveBeenCalledWith(credentials)
    expect(accessToken()).toBeNull()
  })

  it('validates the account at login and allows navigation through the workspace', async () => {
    vi.mocked(loginAccount).mockResolvedValue('session-token')
    vi.mocked(getCurrentUser).mockResolvedValue(account)
    const { router, auth } = createSession()
    await auth.signIn(credentials)
    expect(getCurrentUser).toHaveBeenCalledOnce()
    for (const name of ['dashboard', 'library', 'reader', 'analysis', 'assistant', 'compare', 'settings']) {
      await router.push({ name })
      expect(router.currentRoute.value.name).toBe(name)
    }
    auth.signOut()
    await router.push('/library')
    expect(router.currentRoute.value.name).toBe('login')
    expect(accessToken()).toBeNull()
  })

  it('rehydrates a valid access token on a direct workspace visit', async () => {
    setAccessToken('persisted-token')
    vi.mocked(getCurrentUser).mockResolvedValue(account)
    const { router, auth } = createSession()
    await router.push('/settings')
    expect(router.currentRoute.value.name).toBe('settings')
    expect(auth.user).toEqual(account)
  })

  it('clears a rejected access token and keeps protected pages locked', async () => {
    setAccessToken('expired-token')
    vi.mocked(getCurrentUser).mockRejectedValue(new ApiError('Expired', 401))
    const { router, auth } = createSession()
    await router.push('/')
    expect(router.currentRoute.value.name).toBe('login')
    expect(auth.user).toBeNull()
    expect(accessToken()).toBeNull()
  })

  it('reroutes a previously authenticated user when the JWT expires', async () => {
    const clock = vi.spyOn(Date, 'now').mockReturnValue(10_000)
    try {
      setAccessToken(`header.${btoa(JSON.stringify({ exp: 20 }))}.signature`)
      vi.mocked(getCurrentUser).mockResolvedValue(account)
      const { router, auth } = createSession()
      await router.push('/')
      expect(auth.user).toEqual(account)
      clock.mockReturnValue(20_000)
      await router.push('/settings')
      expect(router.currentRoute.value.name).toBe('login')
      expect(accessToken()).toBeNull()
    } finally {
      clock.mockRestore()
    }
  })

  it('keeps protected pages locked while an unavailable backend prevents restoration', async () => {
    setAccessToken('persisted-token')
    vi.mocked(getCurrentUser).mockRejectedValue(new ApiError('Unavailable', 503))
    const { router, auth } = createSession()
    await router.push('/reader')
    expect(router.currentRoute.value.name).toBe('login')
    expect(auth.restoreError).not.toBe('')
    expect(getCurrentUser).toHaveBeenCalledOnce()
  })

  it('limits the return destination to an internal protected route', () => {
    const { router } = createSession()
    expect(resolveLoginRedirect(router, '/reader?tab=notes')).toBe('/reader?tab=notes')
    for (const target of ['//example.com', '/\\example.com', 'https://example.com', '/login', '/unknown']) {
      expect(resolveLoginRedirect(router, target)).toEqual({ name: 'dashboard' })
    }
  })
})
