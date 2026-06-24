// 数据看板统计（模块 6）。
import request from './request'

export const dashboardApi = {
  overview: () => request.get('/dashboard/overview'),
  trends: (period = 'day') => request.get('/dashboard/trends', { params: { period } }),
  intents: () => request.get('/dashboard/intents'),
  hotQuestions: (limit = 10) =>
    request.get('/dashboard/hot-questions', { params: { limit } }),
  sentimentTrend: () => request.get('/dashboard/sentiment-trend'),
}
