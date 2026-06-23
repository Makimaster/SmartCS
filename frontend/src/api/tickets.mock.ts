export interface TicketItem {
  id: string
  order_id: string
  user_id: string
  user_name: string
  user_phone: string
  type: 'return' | 'exchange' | 'refund' | 'complaint'
  status: 'pending' | 'processing' | 'completed'
  description: string
  sentiment: number
  summary: string
  created_at: string
  updated_at: string
}

const mockTickets: TicketItem[] = [
  {
    id: 'T001',
    order_id: 'DD20240615001',
    user_id: 'U001',
    user_name: '张三',
    user_phone: '138****1234',
    type: 'return',
    status: 'pending',
    description: '商品收到后发现有划痕，希望退货。',
    sentiment: 2,
    summary: '用户收到商品有划痕，要求退货。',
    created_at: '2024-06-15 10:30:00',
    updated_at: '2024-06-15 10:30:00',
  },
  {
    id: 'T002',
    order_id: 'DD20240614002',
    user_id: 'U002',
    user_name: '李四',
    user_phone: '139****5678',
    type: 'refund',
    status: 'processing',
    description: '下单后不想要了，申请退款。',
    sentiment: 3,
    summary: '用户取消订单，申请退款。',
    created_at: '2024-06-14 16:20:00',
    updated_at: '2024-06-15 09:15:00',
  },
  {
    id: 'T003',
    order_id: 'DD20240613003',
    user_id: 'U003',
    user_name: '王五',
    user_phone: '137****9012',
    type: 'exchange',
    status: 'completed',
    description: '尺码不合适，需要换货。',
    sentiment: 4,
    summary: '用户尺码不合适，已完成换货。',
    created_at: '2024-06-13 11:00:00',
    updated_at: '2024-06-14 14:30:00',
  },
  {
    id: 'T004',
    order_id: 'DD20240612004',
    user_id: 'U004',
    user_name: '赵六',
    user_phone: '136****3456',
    type: 'complaint',
    status: 'pending',
    description: '物流太慢了，等了一周还没到。',
    sentiment: 1,
    summary: '用户投诉物流延迟，情绪非常不满。',
    created_at: '2024-06-12 08:45:00',
    updated_at: '2024-06-12 08:45:00',
  },
  {
    id: 'T005',
    order_id: 'DD20240611005',
    user_id: 'U005',
    user_name: '钱七',
    user_phone: '135****7890',
    type: 'return',
    status: 'processing',
    description: '商品与描述不符，申请退货。',
    sentiment: 2,
    summary: '用户反馈商品与描述不符。',
    created_at: '2024-06-11 15:00:00',
    updated_at: '2024-06-12 10:20:00',
  },
]

export function mockGetTickets(status: string): TicketItem[] {
  if (status && status !== 'all') {
    return mockTickets.filter(t => t.status === status)
  }
  return mockTickets
}

export function mockGetTicket(id: string): TicketItem | null {
  return mockTickets.find(t => t.id === id) || null
}

export function mockUpdateTicketStatus(id: string, status: 'pending' | 'processing' | 'completed'): boolean {
  const index = mockTickets.findIndex(t => t.id === id)
  if (index === -1) return false
  mockTickets[index] = {
    ...mockTickets[index],
    status,
    updated_at: new Date().toLocaleString('zh-CN'),
  }
  return true
}
