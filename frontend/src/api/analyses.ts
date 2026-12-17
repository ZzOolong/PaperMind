import { ApiError, api } from './client'

export const analysisDimensions = [
  ['background', '研究背景'],
  ['research_question', '研究问题'],
  ['core_method', '核心方法'],
  ['network_architecture', '网络架构'],
  ['innovations', '创新点'],
  ['experimental_design', '实验设计'],
  ['experimental_results', '实验结果'],
  ['limitations', '局限性'],
] as const

type Dimension = typeof analysisDimensions[number][0]
interface Evidence { page: number; quote: string }
export type AnalysisResult = Record<Dimension, Evidence[] | '未提及'>
export interface AnalysisRecord {
  id: number
  status: 'running' | 'ready' | 'failed'
  provider: string
  model: string | null
  created_at: string
  finished_at: string | null
  error_code: string | null
}
export interface AnalysisDetail extends AnalysisRecord { result: AnalysisResult | null }

const malformed = () => new ApiError('分析接口返回的数据格式有误。')
const object = (value: unknown): value is Record<string, unknown> =>
  typeof value === 'object' && value !== null
const positiveInt = (value: unknown): value is number =>
  typeof value === 'number' && Number.isSafeInteger(value) && value > 0
const optionalText = (value: unknown) => value === null || typeof value === 'string'

function parseRecord(value: unknown): AnalysisRecord {
  if (!object(value) || !positiveInt(value.id)
    || (value.status !== 'running' && value.status !== 'ready' && value.status !== 'failed')
    || typeof value.provider !== 'string' || typeof value.created_at !== 'string'
    || !optionalText(value.model) || !optionalText(value.finished_at) || !optionalText(value.error_code)) {
    throw malformed()
  }
  return value as unknown as AnalysisRecord
}

function parseResult(value: unknown): AnalysisResult {
  if (!object(value)) throw malformed()
  for (const [key] of analysisDimensions) {
    const dimension = value[key]
    if (dimension === '未提及') continue
    if (!Array.isArray(dimension) || !dimension.length || !dimension.every(
      (item: unknown) => object(item) && positiveInt(item.page) && typeof item.quote === 'string',
    )) throw malformed()
  }
  return value as AnalysisResult
}

export async function fetchAnalyses(paper: number, beforeId?: number): Promise<AnalysisRecord[]> {
  const { data } = await api.get<unknown>(`/papers/${paper}/analyses`, { params: { before_id: beforeId } })
  if (!Array.isArray(data)) throw malformed()
  return data.map(parseRecord)
}

export async function fetchAnalysis(paper: number, id: number): Promise<AnalysisDetail> {
  const { data } = await api.get<unknown>(`/papers/${paper}/analyses/${id}`)
  const record = parseRecord(data)
  if (!object(data)) throw malformed()
  return { ...record, result: data.result === null ? null : parseResult(data.result) }
}

export async function startAnalysis(paper: number): Promise<AnalysisRecord> {
  const { data } = await api.post<unknown>(`/papers/${paper}/analyses`)
  return parseRecord(data)
}

const failureMessages: Record<string, string> = {
  ai_timeout: '模型调用超时，可以重新分析。',
  ai_invalid_analysis: '模型返回的 JSON 或引文未通过校验。',
  ai_provider_unavailable: '模型服务暂不可用，可以稍后重试。',
  ai_provider_rejected: '模型服务拒绝了请求，请检查后端供应商配置。',
  ai_provider_response: '模型服务返回了无法识别的响应。',
  ai_interrupted: '分析在服务重启或任务中断后过期，可以重新分析。',
  ai_no_text: '这份 PDF 没有可分析的提取文本。',
}

export function analysisFailure(code: string | null): string {
  return (code && Object.hasOwn(failureMessages, code) && failureMessages[code]) || '分析失败，请稍后重试。'
}
