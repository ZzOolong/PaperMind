import axios, { AxiosError } from 'axios'
import { accessToken } from '../auth/token'

const messages = new Map([
  ['invalid_credentials', '邮箱或密码有误，或会话已失效。'],
  ['email_in_use', '该邮箱已注册，请直接登录。'],
  ['auth_not_configured', '后端尚未配置身份验证，请联系管理员。'],
  ['paper_not_found', '找不到这篇文献。'],
  ['pdf_not_found', '找不到这篇文献的 PDF。'],
  ['invalid_pdf', '文件无效，请选择可打开的 PDF。'],
  ['pdf_too_large', 'PDF 超过上传大小限制。'],
  ['http_413', 'PDF 超过上传大小限制。'],
  ['encrypted_pdf', '暂不支持有密码保护的 PDF。'],
  ['pdf_page_limit', 'PDF 页数超出处理上限。'],
  ['duplicate_pdf', '此 PDF 已在你的文献库中。'],
  ['folder_not_found', '文件夹不存在。'],
  ['tag_not_found', '标签不存在。'],
  ['library_duplicate', '文献 DOI 或分类名称重复。'],
  ['library_conflict', '文献库已变化，请刷新后重试。'],
  ['invalid_page', '页码超出 PDF 范围。'],
  ['ai_no_text', '这份 PDF 没有可用于分析的提取文本。'],
  ['ai_not_configured', '请配置后端 LLM 供应商，或启用 Mock 模式。'],
  ['ai_already_running', '这篇论文已有分析任务正在运行。'],
  ['comparison_analysis_required', '请先完成所选论文的 AI 分析。'],
  ['comparison_invalid', '模型给出的对比未通过原文证据校验。'],
  ['comparison_not_found', '找不到该对比记录。'],
  ['note_not_found', '找不到该阅读笔记。'],
  ['rag_no_text', '所选 PDF 缺少可检索的原文文本。'],
  ['rag_paper_not_found', '所选论文或 PDF 已不可用。'],
  ['rag_session_not_found', '找不到此聊天会话。'],
  ['rag_scope_changed', '会话中的论文已移除，请新建会话。'],
  ['rag_index_unavailable', '向量索引暂不可用，请稍后重试。'],
  ['rag_invalid_citation', '模型给出的引用未通过校验，请重新提问。'],
  ['rag_invalid_answer', '模型回答格式有误，请重新提问。'],
  ['rag_concurrent_turn', '会话已有新消息，请重新打开会话再提问。'],
  ['ai_timeout', '模型调用超时，请稍后重试。'],
  ['ai_provider_rejected', '模型服务拒绝了请求，请检查后端配置。'],
  ['ai_provider_response', '模型服务返回了无法识别的响应。'],
  ['ai_provider_unavailable', '模型服务暂不可用，请稍后重试。'],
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
  if (status === 404) return new ApiError('请求的资源不存在。', status)
  if (status === 413) return new ApiError('PDF 超过上传大小限制。', status)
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
