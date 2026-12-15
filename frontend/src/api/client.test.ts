import { AxiosError, AxiosHeaders } from 'axios'
import type { AxiosResponse, InternalAxiosRequestConfig } from 'axios'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { accessToken, setAccessToken } from '../auth/token'
import { api, publicApi, subscribeUnauthorized } from './client'

function response(config: InternalAxiosRequestConfig, status: number, code = ''): AxiosResponse {
  return { config, status, statusText: '', headers: new AxiosHeaders(), data: { detail: { code } } }
}

afterEach(() => {
  setAccessToken(null)
  subscribeUnauthorized(() => {})
})

describe('API client', () => {
  it('sends Bearer only on authenticated requests', async () => {
    setAccessToken('session-token')
    const adapter = vi.fn(async (config: InternalAxiosRequestConfig) => response(config, 200))
    await api.get('/auth/me', { adapter })
    await publicApi.get('/health', { adapter })
    expect(adapter.mock.calls[0]?.[0].headers.get('Authorization')).toBe('Bearer session-token')
    expect(adapter.mock.calls[1]?.[0].headers.has('Authorization')).toBe(false)
  })

  it('signals an unauthorized current session and normalizes its error', async () => {
    setAccessToken('session-token')
    const handler = vi.fn()
    subscribeUnauthorized(handler)
    await expect(api.get('/auth/me', {
      adapter: async (config) => {
        throw new AxiosError('Sensitive transport info', undefined, config, undefined,
          response(config, 401, 'invalid_credentials'))
      },
    })).rejects.toMatchObject({ status: 401, message: '邮箱或密码有误，或会话已失效。' })
    expect(handler).toHaveBeenCalledOnce()
  })

  it('keeps a newer session when a stale request fails', async () => {
    setAccessToken('old-token')
    const handler = vi.fn()
    subscribeUnauthorized(handler)
    await expect(api.get('/auth/me', {
      adapter: async (config) => {
        setAccessToken('new-token')
        throw new AxiosError('Unauthorized', undefined, config, undefined, response(config, 401))
      },
    })).rejects.toMatchObject({ status: 401 })
    expect(handler).not.toHaveBeenCalled()
    expect(accessToken()).toBe('new-token')
  })

  it('maps duplicate registration and keeps public requests from expiring sessions', async () => {
    const handler = vi.fn()
    subscribeUnauthorized(handler)
    await expect(publicApi.post('/auth/register', {}, {
      adapter: async (config) => {
        throw new AxiosError('Conflict', undefined, config, undefined,
          response(config, 409, 'email_in_use'))
      },
    })).rejects.toMatchObject({ status: 409, message: '该邮箱已注册，请直接登录。' })
    expect(handler).not.toHaveBeenCalled()
  })
})
