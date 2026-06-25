// 推荐接口（模块 6 对接模块 4）。
import request from './request'

export const recommendApi = {
  personalized: (payload: Record<string, unknown>) =>
    request.post('/recommend/personalized', payload),
  hot: (category = '', limit = 10) =>
    request.get('/recommend/hot', { params: { category, limit } }),
  related: (productId: number, limit = 5) =>
    request.get(`/recommend/related/${productId}`, { params: { limit } }),
  rebuildEmbeddings: () => request.post('/recommend/products/rebuild-embeddings'),
}
