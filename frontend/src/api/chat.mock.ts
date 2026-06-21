import type { SSEHandlers } from './chat'
import type { Product } from '@/stores/chat'

interface MockResponse {
  thinking: string
  tool_call: string
  content: string
  products?: Product[]
}

// Mock 商品数据（符合 data-contracts.md 推荐商品卡片结构）
const mockProducts: Product[] = [
  {
    id: 'P001',
    name: '华为 Mate60 Pro 智能手机',
    price: 6999.00,
    image: 'https://picsum.photos/seed/phone/200/200',
    tags: ['5G', '旗舰', '爆款'],
  },
  {
    id: 'P002',
    name: 'AirPods Pro 3 代蓝牙耳机',
    price: 1899.00,
    image: 'https://picsum.photos/seed/earphone/200/200',
    tags: ['降噪', '苹果生态', '热卖'],
  },
  {
    id: 'P003',
    name: '小米手环 8 Pro 运动手表',
    price: 399.00,
    image: 'https://picsum.photos/seed/watch/200/200',
    tags: ['健康监测', '长续航'],
  },
]

// Mock 回复话术
const mockResponses: Record<string, MockResponse> = {
  '查订单': {
    thinking: '正在识别用户意图...',
    tool_call: '正在查询您的订单信息...',
    content: `您好！我帮您查到以下订单信息：

📦 **订单号：** DD20240615001
🛍️ **商品：** 华为 Mate60 Pro × 1
💰 **金额：** ¥6999.00
📍 **状态：** 已发货
🚚 **物流：** 顺丰速运 SF1234567890
📅 **预计送达：** 6月20日

需要我帮您催单或者查看其他订单吗？`,
  },
  '退货': {
    thinking: '正在识别售后请求...',
    tool_call: '正在查询售后政策...',
    content: `您好！关于退货申请，我为您说明一下：

📋 **退货政策：**
• 7天内无理由退货（商品完好）
• 15天内质量问题包退换
• 运费说明：质量问题我们承担运费

🔧 **退货流程：**
1. 进入"我的订单" → 点击"申请售后"
2. 选择退货原因并上传照片
3. 提交后等待审核（1-2个工作日）
4. 审核通过后，将商品寄回指定地址

请问您是需要退货哪个订单呢？`,
  },
  '优惠': {
    thinking: '正在检索优惠活动...',
    tool_call: '正在为您推荐热门商品...',
    content: `🎉 **今日限时优惠活动：**

您好！我为您整理了以下热门商品和优惠信息：

`,
    products: mockProducts,
  },
}

const defaultResponse: MockResponse = {
  thinking: '正在分析您的问题...',
  tool_call: '正在检索知识库...',
  content: `您好！感谢您的咨询 😊

我是 SmartCS 智能客服，很高兴为您服务！

**我可以帮您：**
• 📦 查询订单状态和物流信息
• 🔄 办理退货、换货、售后业务
• 🛍️ 推荐热门商品和优惠活动
• 📋 解答退换货政策疑问

请告诉我您需要什么帮助？`,
}

/**
 * Mock SSE 流式对话（符合 data-contracts.md 标准）
 * event: thinking → tool_call → token(逐字) → recommend/done
 */
export function mockStreamChat(
  payload: { session_id: string; message: string },
  handlers: SSEHandlers,
): Promise<void> {
  return new Promise((resolve) => {
    const msg = payload.message.toLowerCase()

    // 根据用户消息匹配 Mock 响应
    let response = defaultResponse
    if (msg.includes('订单') || msg.includes('查订单')) {
      response = mockResponses['查订单']
    } else if (msg.includes('退货') || msg.includes('我要退货')) {
      response = mockResponses['退货']
    } else if (msg.includes('优惠') || msg.includes('推荐') || msg.includes('礼物')) {
      response = mockResponses['优惠']
    }

    const { thinking, tool_call, content, products } = response

    // 模拟异步流程
    const steps = [
      // Step 1: thinking
      () => {
        handlers.onThinking?.(thinking)
        setTimeout(step2, 800)
      },
      // Step 2: tool_call
      () => {
        handlers.onToolCall?.(tool_call)
        setTimeout(step3, 1000)
      },
      // Step 3: token (逐字打印)
      () => {
        let i = 0
        const interval = setInterval(() => {
          if (i < content.length) {
            handlers.onToken?.(content[i])
            i++
          } else {
            clearInterval(interval)
            setTimeout(step4, 300)
          }
        }, 20)
      },
      // Step 4: recommend products
      () => {
        if (products) {
          handlers.onRecommend?.(products)
        }
        setTimeout(step5, 500)
      },
      // Step 5: done
      () => {
        handlers.onDone?.({ session_id: payload.session_id })
        resolve()
      },
    ]

    const step2 = () => { steps[1]() }
    const step3 = () => { steps[2]() }
    const step4 = () => { steps[3]() }
    const step5 = () => { steps[4]() }

    // 开始执行
    steps[0]()
  })
}
