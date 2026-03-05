/**
 * Typed API client — all backend calls go through here.
 */

import axios from 'axios'

const BASE_URL = import.meta.env.VITE_API_URL ?? ''

export const api = axios.create({
  baseURL: `${BASE_URL}/api`,
  headers: { 'Content-Type': 'application/json' },
})

// Attach JWT token to every request
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// ── Types ──────────────────────────────────────────────────────────────────────

export interface LoginResponse {
  access_token: string
  token_type: string
}

export interface UserResponse {
  id: string
  email: string
  full_name: string
  role: string
}

export interface DocumentResponse {
  id: string
  filename: string
  original_filename: string
  document_type: string
  status: string
  total_chunks: number
  client_name: string | null
  ticker: string | null
  file_size_bytes: number
  created_at: string
  indexed_at: string | null
}

export interface SourceCitation {
  chunk_id: string
  document_id: string
  section_title: string | null
  page_number: number | null
  rerank_score: number | null
}

export interface ChatResponse {
  response: string
  session_id: string
  query_intent: string | null
  source_citations: SourceCitation[]
  pii_detected: boolean
  latency_ms: number
  token_usage: { prompt_tokens: number; completion_tokens: number; total_tokens: number }
  model_used: string
}

export interface ReportResponse {
  session_id: string
  data: Record<string, unknown>
  raw_response: string
  source_citations: SourceCitation[]
  latency_ms: number
  token_usage: Record<string, number>
}

export interface AuditLogItem {
  id: string
  session_id: string
  query: string
  action_type: string
  prompt_version: string
  model_used: string
  latency_ms: number
  total_tokens: number
  pii_detected: boolean
  created_at: string
}

export interface PaginatedAuditLogs {
  items: AuditLogItem[]
  total: number
  page: number
  page_size: number
}

// ── Auth ───────────────────────────────────────────────────────────────────────

export const authApi = {
  login: (email: string, password: string) => {
    const form = new FormData()
    form.append('username', email)
    form.append('password', password)
    return api.post<LoginResponse>('/auth/login', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },
  me: () => api.get<UserResponse>('/auth/me'),
  register: (email: string, password: string, full_name: string) =>
    api.post<UserResponse>('/auth/register', { email, password, full_name }),
}

// ── Documents ──────────────────────────────────────────────────────────────────

export const documentsApi = {
  list: (params?: { client_name?: string; status?: string }) =>
    api.get<DocumentResponse[]>('/documents/', { params }),
  upload: (file: File, meta: { document_type?: string; client_name?: string; ticker?: string }) => {
    const form = new FormData()
    form.append('file', file)
    if (meta.document_type) form.append('document_type', meta.document_type)
    if (meta.client_name) form.append('client_name', meta.client_name)
    if (meta.ticker) form.append('ticker', meta.ticker)
    form.append('auto_ingest', 'true')
    return api.post<DocumentResponse>('/documents/upload', form, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
  },
  get: (id: string) => api.get<DocumentResponse>(`/documents/${id}`),
  delete: (id: string) => api.delete(`/documents/${id}`),
  reIngest: (id: string) => api.post<DocumentResponse>(`/documents/${id}/ingest`),
}

// ── Chat ───────────────────────────────────────────────────────────────────────

export const chatApi = {
  query: (body: { query: string; session_id?: string; document_ids?: string[]; client_name?: string }) =>
    api.post<ChatResponse>('/chat/', body),
}

// ── Reports ────────────────────────────────────────────────────────────────────

export const reportsApi = {
  summarize: (document_ids: string[], client_name?: string) =>
    api.post<ReportResponse>('/reports/summarize', { document_ids, client_name }),
  riskNotes: (document_ids: string[], client_name?: string) =>
    api.post<ReportResponse>('/reports/risk-notes', { document_ids, client_name }),
  draftEmail: (document_ids: string[], email_purpose: string, client_name?: string) =>
    api.post<ReportResponse>('/reports/draft-email', { document_ids, email_purpose, client_name }),
}

// ── Audit ─────────────────────────────────────────────────────────────────────

export const auditApi = {
  list: (params?: { page?: number; page_size?: number; action_type?: string }) =>
    api.get<PaginatedAuditLogs>('/audit/', { params }),
  get: (id: string) => api.get(`/audit/${id}`),
}

