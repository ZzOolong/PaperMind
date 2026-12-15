import { ApiError, api } from './client'

export interface LibraryItem { id: number; name: string }
export interface PaperDocument {
  id: number
  page_count: number | null
  last_page: number
  parse_status: 'pending' | 'ready' | 'no_text' | 'failed'
  parse_error: string | null
}
export interface Paper {
  id: number
  title: string
  authors: string | null
  abstract: string | null
  doi: string | null
  publication_year: number | null
  folder_id: number | null
  tags: LibraryItem[]
  document: PaperDocument | null
}
export interface PaperInput {
  title: string
  authors: string | null
  abstract: string | null
  doi: string | null
  publication_year: number | null
  folder_id: number | null
  tag_ids: number[]
}
interface PaperPage { items: Paper[]; total: number; page: number; page_size: number }
export type Classification = 'folders' | 'tags'

const invalidResponse = () => new ApiError('文献接口响应格式有误。')
const isObject = (value: unknown): value is Record<string, unknown> =>
  typeof value === 'object' && value !== null
const isId = (value: unknown): value is number =>
  typeof value === 'number' && Number.isSafeInteger(value) && value > 0
const optionalId = (value: unknown) => value === null || isId(value)
const optionalText = (value: unknown) => value === null || typeof value === 'string'

function isItem(value: unknown): value is LibraryItem {
  return isObject(value) && isId(value.id) && typeof value.name === 'string'
}

function isDocument(value: unknown): value is PaperDocument {
  return isObject(value) && isId(value.id) && optionalId(value.page_count) && isId(value.last_page)
    && typeof value.parse_status === 'string'
    && ['pending', 'ready', 'no_text', 'failed'].includes(value.parse_status)
    && optionalText(value.parse_error)
}

function paperResponse(value: unknown): Paper {
  if (isObject(value) && isId(value.id) && typeof value.title === 'string'
    && optionalText(value.authors) && optionalText(value.abstract) && optionalText(value.doi)
    && optionalId(value.publication_year) && optionalId(value.folder_id)
    && Array.isArray(value.tags) && value.tags.every(isItem)
    && (value.document === null || isDocument(value.document))) {
    return value as unknown as Paper
  }
  throw invalidResponse()
}

export async function getLibrary(params: { q: string; page: number; folder_id?: number; tag_id?: number },
  signal?: AbortSignal): Promise<PaperPage> {
  const { data } = await api.get<unknown>('/papers', { params, signal })
  if (!isObject(data) || !Array.isArray(data.items) || typeof data.total !== 'number'
    || !Number.isSafeInteger(data.total) || data.total < 0 || !isId(data.page) || !isId(data.page_size)) {
    throw invalidResponse()
  }
  return { items: data.items.map(paperResponse), total: data.total, page: data.page, page_size: data.page_size }
}

export async function getPaper(id: number, signal?: AbortSignal): Promise<Paper> {
  const { data } = await api.get<unknown>(`/papers/${id}`, { signal })
  return paperResponse(data)
}

export async function savePaper(paper: PaperInput, id?: number): Promise<Paper> {
  const { data } = id === undefined
    ? await api.post<unknown>('/papers', paper)
    : await api.patch<unknown>(`/papers/${id}`, paper)
  return paperResponse(data)
}

export async function deletePaper(id: number): Promise<void> {
  await api.delete(`/papers/${id}`)
}

export async function uploadPdf(file: File, onProgress: (percent: number | null) => void): Promise<Paper> {
  const form = new FormData()
  form.append('file', file)
  const { data } = await api.post<unknown>('/papers/upload', form, {
    timeout: 180_000,
    onUploadProgress: ({ progress }) => onProgress(progress === undefined ? null : Math.round(progress * 100)),
  })
  return paperResponse(data)
}

export async function getPdf(id: number, signal: AbortSignal): Promise<ArrayBuffer> {
  const { data } = await api.get<ArrayBuffer>(`/papers/${id}/pdf`, {
    responseType: 'arraybuffer', timeout: 60_000, signal,
  })
  if (!(data instanceof ArrayBuffer) || !data.byteLength) throw invalidResponse()
  return data
}

export async function saveProgress(id: number, page: number): Promise<void> {
  await api.put(`/papers/${id}/progress`, { page })
}

export async function getClassification(kind: Classification): Promise<LibraryItem[]> {
  const { data } = await api.get<unknown>(`/${kind}`)
  if (!Array.isArray(data) || !data.every(isItem)) throw invalidResponse()
  return data
}

export async function saveClassification(kind: Classification, name: string, id?: number): Promise<void> {
  if (id === undefined) await api.post(`/${kind}`, { name })
  else await api.patch(`/${kind}/${id}`, { name })
}

export async function deleteClassification(kind: Classification, id: number): Promise<void> {
  await api.delete(`/${kind}/${id}`)
}

export function parseMessage(document: PaperDocument | null) {
  if (!document) return '未附 PDF'
  if (document.parse_status === 'no_text') return '无法提取文本，可能为扫描件。可照常阅读。'
  if (document.parse_status === 'failed') {
    return document.parse_error === 'text_limit'
      ? '提取的文本超出处理上限，可照常阅读原始 PDF。' : '文本解析失败，可尝试打开原始 PDF。'
  }
  return document.parse_status === 'ready' ? '文本已解析' : '尚未解析'
}
