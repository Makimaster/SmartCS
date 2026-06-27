// 推荐接口（模块 6 对接模块 4）。
import request from './request'

export type RecommendEventType = 'exposure' | 'click' | 'add_to_cart' | 'purchase'
export type RecommendationStrategy = 'semantic' | 'popular' | 'collaborative'

export interface RecommendEventPayload {
  event_type: RecommendEventType
  request_id: string
  product_id: number
  strategy: RecommendationStrategy
  position: number
  session_id?: string
  user_id?: string
}

export const recommendApi = {
  personalized: (payload: Record<string, unknown>) =>
    request.post('/recommend/personalized', payload),
  hot: (category = '', limit = 10) =>
    request.get('/recommend/hot', { params: { category, limit } }),
  related: (productId: number, limit = 5) =>
    request.get(`/recommend/related/${productId}`, { params: { limit } }),
  rebuildEmbeddings: () => request.post('/recommend/products/rebuild-embeddings'),
  recordEvent: (payload: RecommendEventPayload) =>
    request.post('/recommend/events', payload),
}
