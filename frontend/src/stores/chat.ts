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
  time?: string
}

export interface OrderItem {
  order_id: number
  total_amount: number
  status: string
  created_at: string
  items?: { product_id: number; name: string; quantity: number; unit_price: number }[]
}

export const useChatStore = defineStore('chat', () => {
  const sessionId = ref<string>(`web-${Date.now()}`)
  const messages = ref<ChatMessage[]>([])
  const streaming = ref(false)
  const toolStatus = ref<string>('')
  const userPhone = ref<string>(localStorage.getItem('smartcs_phone') || '')
  const isLoggedIn = ref(!!userPhone.value)

  function setPhone(phone: string) {
    userPhone.value = phone
    isLoggedIn.value = true
    localStorage.setItem('smartcs_phone', phone)
  }

  function logout() {
    userPhone.value = ''
    isLoggedIn.value = false
    localStorage.removeItem('smartcs_phone')
    messages.value = []
    sessionId.value = `web-${Date.now()}`
  }

  function pushMessage(msg: ChatMessage) {
    messages.value.push({ ...msg, time: new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' }) })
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

  return {
    sessionId, messages, streaming, toolStatus,
    userPhone, isLoggedIn,
    setPhone, logout,
    pushMessage, appendToLast, setToolStatus, clearToolStatus, addProducts,
  }
})
