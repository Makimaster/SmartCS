// 知识库 CRUD（模块 6 对接模块 1）。
import request from './request'

export interface KnowledgeItem {
  id: string
  question: string
  answer: string
  category: string
  score?: number
  updated_at?: string
  source_file?: string
  metadata?: Record<string, unknown>
}

export const knowledgeApi = {
  list: (params: { page?: number; size?: number; category?: string }) =>
    request.get('/knowledge', { params }),
  create: (payload: Pick<KnowledgeItem, 'question' | 'answer' | 'category'>) =>
    request.post('/knowledge', payload),
  update: (docId: string, payload: Pick<KnowledgeItem, 'question' | 'answer' | 'category'>) =>
    request.put(`/knowledge/${docId}`, payload),
  upload: (file: File) => {
    const fd = new FormData()
    fd.append('file', file)
    return request.post('/knowledge/upload', fd)
  },
  remove: (docId: string) => request.delete(`/knowledge/${docId}`),
  batchDelete: (ids: string[]) => request.post('/knowledge/batch-delete', { ids }),
  removeBySource: (sourceFile: string) =>
    request.delete(`/knowledge/source/${encodeURIComponent(sourceFile)}`),
  stats: () => request.get('/knowledge/stats'),
  search: (query: string, topK = 5, category?: string) =>
    request.post('/knowledge/search', { query, top_k: topK, category }),
}
