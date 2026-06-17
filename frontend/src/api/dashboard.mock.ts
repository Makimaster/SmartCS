export interface OverviewStats {
  today_conversations: number
  auto_solve_rate: number
  avg_response_time: number
  satisfaction_score: number
}

export interface TrendData {
  labels: string[]
  values: number[]
}

export interface IntentDistribution {
  name: string
  value: number
}

export interface HotQuestion {
  question: string
  count: number
}

export interface SentimentTrend {
  labels: string[]
  scores: number[]
}

export function mockGetOverview(): OverviewStats {
  return {
    today_conversations: Math.floor(Math.random() * 500) + 800,
    auto_solve_rate: Math.random() * 15 + 80,
    avg_response_time: Math.floor(Math.random() * 300) + 500,
    satisfaction_score: Math.random() * 10 + 85,
  }
}

export function mockGetTrends(period: string = 'day'): TrendData {
  if (period === 'hour') {
    const hours = Array.from({ length: 24 }, (_, i) => `${i}:00`)
    const values = hours.map(() => Math.floor(Math.random() * 80) + 20)
    return { labels: hours, values }
  }
  const days = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']
  const values = days.map(() => Math.floor(Math.random() * 300) + 600)
  return { labels: days, values }
}

export function mockGetIntentDistribution(): IntentDistribution[] {
  return [
    { name: 'FAQ', value: Math.floor(Math.random() * 20) + 35 },
    { name: '订单', value: Math.floor(Math.random() * 15) + 20 },
    { name: '售后', value: Math.floor(Math.random() * 10) + 15 },
    { name: '推荐', value: Math.floor(Math.random() * 10) + 10 },
    { name: '其他', value: Math.floor(Math.random() * 10) + 5 },
  ]
}

export function mockGetHotQuestions(limit: number = 10): HotQuestion[] {
  const questions = [
    '如何申请退货？',
    '包邮政策是什么？',
    '可以开发票吗？',
    '商品质量有问题怎么办？',
    '订单多久能发货？',
    '支持7天无理由退换货吗？',
    '如何修改收货地址？',
    '退换货运费谁承担？',
    '优惠券怎么使用？',
    '商品如何保修？',
  ]
  return questions.slice(0, limit).map(q => ({
    question: q,
    count: Math.floor(Math.random() * 150) + 50,
  }))
}

export function mockGetSentimentTrend(): SentimentTrend {
  const hours = Array.from({ length: 24 }, (_, i) => `${i}:00`)
  const scores = hours.map(() => Math.random() * 15 + 75)
  return { labels: hours, scores }
}
