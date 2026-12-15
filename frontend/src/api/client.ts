import axios, { AxiosError } from 'axios'
import { accessToken } from '../auth/token'

const messages = new Map([
  ['invalid_credentials', '邮箱或密码有误，或会话已失效。'],
  ['email_in_use', '该邮箱已注册，请直接登录。'],
  ['auth_not_configured', '后端尚未配置身份验证，请联系管理员。'],
  ['paper_not_found', '找不到这篇文献。'],
])

export class ApiError extends Error {
  constructor(message: string, readonly status?: number) {
    super(message)
    this.name = 'ApiError'
  }
}

function normalizeError(error: unknown): ApiError {
  if (!(error instanceof AxiosError)) return new ApiError('请求失败，请重试。')
  const status = error.response?.status
  const detail: unknown = error.response?.data?.detail
  if (typeof detail === 'object' && detail !== null && 'code' in detail) {
    const translated = typeof detail.code === 'string' && messages.get(detail.code)
    if (translated) return new ApiError(translated, status)
  }
  if (status === 422) return new ApiError('请检查表单格式后重试。', status)
  if (error.code === 'ECONNABORTED' || error.code === 'ETIMEDOUT') {
    return new ApiError('请求超时，请稍后重试。')
  }
  if (!status || status >= 500) return new ApiError('服务暂不可用，请检查后端连接。', status)
  return new ApiError('请求失败，请重试。', status)
}

let onUnauthorized: (() => void) | undefined

export function subscribeUnauthorized(handler: () => void): void {
  onUnauthorized = handler
}

function createClient(authenticated: boolean) {
  const client = axios.create({ baseURL: '/api/v1', timeout: 5000 })
  if (authenticated) {
    client.interceptors.request.use((request) => {
      const token = accessToken()
      if (token) request.headers.set('Authorization', `Bearer ${token}`)
      return request
    })
  }
  client.interceptors.response.use((response) => response, (error: unknown) => {
    const token = accessToken()
    if (authenticated && token && error instanceof AxiosError && error.response?.status === 401
      && error.config?.headers.get('Authorization') === `Bearer ${token}`) {
      onUnauthorized?.()
    }
    return Promise.reject(normalizeError(error))
  })
  return client
}

export const api = createClient(true)
export const publicApi = createClient(false)
