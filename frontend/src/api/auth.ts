import { ApiError, api, publicApi } from './client'

export interface Credentials {
  email: string
  password: string
}

export interface User {
  id: number
  email: string
}

function parseUser(data: unknown): User {
  if (typeof data === 'object' && data !== null && 'id' in data && 'email' in data
    && typeof data.id === 'number' && Number.isSafeInteger(data.id) && data.id > 0
    && typeof data.email === 'string' && data.email.length > 0) {
    return { id: data.id, email: data.email }
  }
  throw new ApiError('账户响应格式有误，请稍后重试。')
}

export async function registerAccount(credentials: Credentials): Promise<User> {
  const { data } = await publicApi.post<unknown>('/auth/register', credentials)
  return parseUser(data)
}

export async function loginAccount(credentials: Credentials): Promise<string> {
  const { data } = await publicApi.post<unknown>('/auth/login', credentials)
  if (typeof data === 'object' && data !== null && 'access_token' in data && 'token_type' in data
    && typeof data.access_token === 'string' && data.access_token.length > 0
    && data.token_type === 'bearer') {
    return data.access_token
  }
  throw new ApiError('登录响应格式有误，请稍后重试。')
}

export async function getCurrentUser(): Promise<User> {
  const { data } = await api.get<unknown>('/auth/me')
  return parseUser(data)
}
