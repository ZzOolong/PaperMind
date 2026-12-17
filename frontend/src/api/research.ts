import { api } from './client'
import type { LibraryItem } from './library'

export const dimensions = {
  research_question: '研究问题', core_method: '核心方法', network_architecture: '网络架构',
  innovations: '创新点', training_method: '训练方法', datasets: '数据集', metrics: '评价指标',
  limitations: '局限性',
} as const

type Dimension = keyof typeof dimensions
interface Fact { id: string; paper_id: number; dimension: Dimension; page: number; quote: string }
interface ComparedPaper { id: number; title: string; analysis_id: number }
interface Observation { dimension: Dimension; relation: 'shared_focus' | 'different_focus'; fact_ids: string[] }
export interface Comparison {
  id: number; created_at: string; provider: string; model: string | null
  result: { papers: ComparedPaper[]; facts: Fact[]; observations: Observation[] }
}
export interface HistoryItem { id: number; created_at: string; titles: string[] }
export interface NoteInput {
  title: string; content: string; page_number: number | null; favorite: boolean; tag_ids: number[]
}
export interface Note {
  id: number; paper_id: number; paper_title: string; title: string; content: string
  page_number: number | null; favorite: boolean; tags: LibraryItem[]; created_at: string
}
export interface NoteFilters { paper_id?: number; favorite?: boolean; tag_id?: number; before_id?: number }

export async function checkComparison(ids: number[]): Promise<number[]> {
  const { data } = await api.post<{ missing_paper_ids: number[] }>('/comparisons/check', { paper_ids: ids })
  return data.missing_paper_ids
}
export async function createComparison(ids: number[]): Promise<Comparison> {
  return (await api.post<Comparison>('/comparisons', { paper_ids: ids }, { timeout: 370_000 })).data
}
export async function comparisonHistory(beforeId?: number): Promise<HistoryItem[]> {
  return (await api.get<HistoryItem[]>('/comparisons', { params: { before_id: beforeId } })).data
}
export async function getComparison(id: number): Promise<Comparison> {
  return (await api.get<Comparison>(`/comparisons/${id}`)).data
}
export async function getNotes(params: NoteFilters): Promise<Note[]> {
  return (await api.get<Note[]>('/notes', { params })).data
}
export async function saveNote(paperId: number, value: NoteInput, id?: number): Promise<Note> {
  return id === undefined
    ? (await api.post<Note>('/notes', { ...value, paper_id: paperId })).data
    : (await api.put<Note>(`/notes/${id}`, value)).data
}
export async function deleteNote(id: number): Promise<void> {
  await api.delete(`/notes/${id}`)
}

function saveFile(data: string, filename: string, mediaType: string) {
  const url = URL.createObjectURL(new Blob([data], { type: mediaType }))
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

export async function exportComparison(id: number) {
  const { data } = await api.get<string>(`/comparisons/${id}/export`, { responseType: 'text' })
  saveFile(data, `comparison-${id}.md`, 'text/markdown;charset=utf-8')
}
export async function exportNotes(params: NoteFilters) {
  const { data } = await api.get<string>('/notes/export', { params, responseType: 'text', timeout: 30000 })
  saveFile(data, 'reading-notes.md', 'text/markdown;charset=utf-8')
}
export async function exportBibtex(ids: number[]) {
  const { data } = await api.post<string>('/exports/bibtex', { paper_ids: ids }, { responseType: 'text' })
  saveFile(data, 'references.bib', 'application/x-bibtex;charset=utf-8')
}
