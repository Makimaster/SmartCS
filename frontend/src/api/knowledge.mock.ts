export interface FAQItem {
  id: string
  question: string
  answer: string
  category: string
  created_at: string
  updated_at: string
}

export interface FAQSearchResult {
  question: string
  answer: string
  score: number
}

export interface KnowledgeStats {
  total: number
  categories: Record<string, number>
}

const mockFAQs: FAQItem[] = [
  {
    id: '1',
    question: '如何申请退货？',
    answer: '您可以在订单详情页点击"申请售后"，选择退货原因并上传照片。审核通过后将商品寄回指定地址即可。',
    category: '售后',
    created_at: '2024-06-01 10:00:00',
    updated_at: '2024-06-01 10:00:00',
  },
  {
    id: '2',
    question: '包邮政策是什么？',
    answer: '订单金额满99元包邮，偏远地区（新疆、西藏）满199元包邮。',
    category: '物流',
    created_at: '2024-06-02 14:30:00',
    updated_at: '2024-06-02 14:30:00',
  },
  {
    id: '3',
    question: '可以开发票吗？',
    answer: '可以的，下单时选择"需要发票"，我们会随商品一同寄出电子发票或纸质发票。',
    category: '支付',
    created_at: '2024-06-03 09:15:00',
    updated_at: '2024-06-03 09:15:00',
  },
  {
    id: '4',
    question: '商品质量有问题怎么办？',
    answer: '收到商品7天内发现质量问题，可申请退换货，运费由我们承担。请先拍照留证。',
    category: '售后',
    created_at: '2024-06-04 16:20:00',
    updated_at: '2024-06-04 16:20:00',
  },
  {
    id: '5',
    question: '订单多久能发货？',
    answer: '一般订单付款后48小时内发货，预售商品以页面标注时间为准。',
    category: '物流',
    created_at: '2024-06-05 11:45:00',
    updated_at: '2024-06-05 11:45:00',
  },
  {
    id: '6',
    question: '支持7天无理由退换货吗？',
    answer: '支持，商品完好、包装齐全的情况下，收到货7天内可申请无理由退换货。',
    category: '售后',
    created_at: '2024-06-06 13:00:00',
    updated_at: '2024-06-06 13:00:00',
  },
  {
    id: '7',
    question: '如何修改收货地址？',
    answer: '订单发货前可在订单详情页修改地址，发货后需要联系客服协助。',
    category: '物流',
    created_at: '2024-06-07 10:30:00',
    updated_at: '2024-06-07 10:30:00',
  },
  {
    id: '8',
    question: '退换货运费谁承担？',
    answer: '质量问题运费由我们承担；无理由退换货，运费由买家承担。',
    category: '售后',
    created_at: '2024-06-08 09:00:00',
    updated_at: '2024-06-08 09:00:00',
  },
]

const categories = ['售后', '物流', '支付', '产品', '其他']

let nextId = 9

export function mockGetFAQs(page: number, size: number, keyword: string, category: string): { items: FAQItem[]; total: number } {
  let filtered = mockFAQs
  if (keyword) {
    filtered = filtered.filter(item => item.question.includes(keyword) || item.answer.includes(keyword))
  }
  if (category && category !== 'all') {
    filtered = filtered.filter(item => item.category === category)
  }
  const total = filtered.length
  const start = (page - 1) * size
  const items = filtered.slice(start, start + size)
  return { items, total }
}

export function mockAddFAQ(data: { question: string; answer: string; category: string }): FAQItem {
  const now = new Date().toLocaleString('zh-CN')
  const item: FAQItem = {
    id: String(nextId++),
    question: data.question,
    answer: data.answer,
    category: data.category,
    created_at: now,
    updated_at: now,
  }
  mockFAQs.push(item)
  return item
}

export function mockUpdateFAQ(id: string, data: { question: string; answer: string; category: string }): FAQItem | null {
  const index = mockFAQs.findIndex(item => item.id === id)
  if (index === -1) return null
  mockFAQs[index] = {
    ...mockFAQs[index],
    ...data,
    updated_at: new Date().toLocaleString('zh-CN'),
  }
  return mockFAQs[index]
}

export function mockDeleteFAQ(id: string): boolean {
  const index = mockFAQs.findIndex(item => item.id === id)
  if (index === -1) return false
  mockFAQs.splice(index, 1)
  return true
}

export function mockSearchFAQ(_query: string): FAQSearchResult[] {
  const results = mockFAQs
    .map(item => ({
      question: item.question,
      answer: item.answer,
      score: Math.random() * 0.5 + 0.5,
    }))
    .sort((a, b) => b.score - a.score)
    .slice(0, 5)
  return results
}

export function mockGetKnowledgeStats(): KnowledgeStats {
  const cats: Record<string, number> = {}
  mockFAQs.forEach(item => {
    cats[item.category] = (cats[item.category] || 0) + 1
  })
  return { total: mockFAQs.length, categories: cats }
}

export { categories }
