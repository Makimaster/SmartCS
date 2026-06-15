import { defineStore } from 'pinia'
import { ref } from 'vue'

export interface ChatMessage {
  role: 'user' | 'assistant'
  content: string
  products?: unknown[]
}

export const useChatStore = defineStore('chat', () => {
  const sessionId = ref<string>(`web-${Date.now()}`)
  const messages = ref<ChatMessage[]>([])
  const streaming = ref(false)

  function pushMessage(msg: ChatMessage) {
    messages.value.push(msg)
  }

  function appendToLast(text: string) {
    const last = messages.value[messages.value.length - 1]
    if (last && last.role === 'assistant') last.content += text
  }

  return { sessionId, messages, streaming, pushMessage, appendToLast }
})
