import { api } from './client'

export interface ChatPaper {
  paper_id: number
  document_id: number
  title: string
  available: boolean
}
export interface Citation extends ChatPaper {
  source_id: string
  page_number: number
  chunk_id: string
  start: number
  end: number
  quote: string
}
export interface ChatTurn {
  number: number
  question: string
  answer: string
  citations: Citation[]
  sufficient: boolean
  provider: string
}
export interface ChatSession {
  id: number
  title: string
  created_at: string
  papers: ChatPaper[]
}
export interface ChatDetail extends ChatSession { turns: ChatTurn[] }

export async function getChats(beforeId?: number): Promise<ChatSession[]> {
  return (await api.get<ChatSession[]>('/chat/sessions', { params: { before_id: beforeId } })).data
}

export async function createChat(paperIds: number[]): Promise<ChatSession> {
  return (await api.post<ChatSession>('/chat/sessions', { paper_ids: paperIds })).data
}

export async function getChat(id: number, beforeTurn?: number): Promise<ChatDetail> {
  return (await api.get<ChatDetail>(`/chat/sessions/${id}`, { params: { before_turn: beforeTurn } })).data
}

export async function askChat(id: number, question: string): Promise<ChatTurn> {
  return (await api.post<ChatTurn>(`/chat/sessions/${id}/turns`, { question }, { timeout: 240_000 })).data
}
