// 知识库 CRUD（模块 6 对接模块 1）。
import request from './request'

export const knowledgeApi = {
  upload: (file: File) => {
    const fd = new FormData()
    fd.append('file', file)
    return request.post('/knowledge/upload', fd)
  },
  remove: (docId: string) => request.delete(`/knowledge/${docId}`),
  stats: () => request.get('/knowledge/stats'),
  search: (query: string) => request.post('/knowledge/search', null, { params: { query } }),
}
