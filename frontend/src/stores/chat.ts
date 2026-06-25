import { defineStore } from 'pinia'
import { ref } from 'vue'

export interface Product {
  id: string
  name: string
  price: number
  image: string
  tags: string[]
}

export interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
  products?: Product[]
  toolStatus?: string
}

export const useChatStore = defineStore('chat', () => {
  const sessionId = ref<string>(`web-${Date.now()}`)
  const messages = ref<ChatMessage[]>([])
  const streaming = ref(false)
  const toolStatus = ref<string>('')

  function pushMessage(msg: ChatMessage) {
    messages.value.push(msg)
  }

  function appendToLast(text: string) {
    const last = messages.value[messages.value.length - 1]
    if (last && last.role === 'assistant') last.content += text
  }

  function setToolStatus(status: string) {
    toolStatus.value = status
  }

  function clearToolStatus() {
    toolStatus.value = ''
  }

  function addProducts(products: Product[]) {
    const last = messages.value[messages.value.length - 1]
    if (last && last.role === 'assistant') {
      // 兼容后端字段名 (product_id/image_url) 和前端 (id/image)
      const mapped = products.map((p: any) => ({
        id: p.id || p.product_id,
        name: p.name,
        price: p.price,
        image: p.image || p.image_url || '',
        tags: p.tags || [],
      }))
      last.products = (last.products || []).concat(mapped)
    }
  }

  return { sessionId, messages, streaming, toolStatus, pushMessage, appendToLast, setToolStatus, clearToolStatus, addProducts }
})
