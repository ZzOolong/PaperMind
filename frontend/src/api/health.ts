import { ApiError, publicApi } from './client'

export async function checkBackend(): Promise<void> {
  const { data } = await publicApi.get<{ status?: string }>('/health')
  if (data?.status !== 'ok') {
    throw new ApiError('健康检查响应格式有误。')
  }
}
