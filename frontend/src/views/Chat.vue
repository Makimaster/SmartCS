<template>
  <div class="chat-page">
    <header class="chat-header">🛒 SmartCS 智能客服</header>

    <div class="chat-body">
      <ChatBubble
        v-for="(m, i) in store.messages"
        :key="i"
        :role="m.role"
        :content="m.content"
      />
      <TypingIndicator v-if="store.streaming" />
    </div>

    <div class="quick-actions">
      <el-button size="small" @click="quick('我要查订单')">查订单</el-button>
      <el-button size="small" @click="quick('我要退货')">我要退货</el-button>
      <el-button size="small" @click="quick('有什么推荐')">最新推荐</el-button>
    </div>

    <div class="chat-input">
      <el-input
        v-model="input"
        type="textarea"
        :rows="2"
        resize="none"
        placeholder="请输入您的问题，Enter 发送 / Shift+Enter 换行"
        :disabled="store.streaming"
        @keydown.enter.exact.prevent="send"
      />
      <el-button type="primary" :loading="store.streaming" @click="send">发送</el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useChatStore } from '@/stores/chat'
import { streamChat } from '@/api/chat'
import ChatBubble from '@/components/ChatBubble.vue'
import TypingIndicator from '@/components/TypingIndicator.vue'

const store = useChatStore()
const input = ref('')

function quick(text: string) {
  input.value = text
  send()
}

async function send() {
  const text = input.value.trim()
  if (!text || store.streaming) return
  input.value = ''
  store.pushMessage({ role: 'user', content: text })
  store.pushMessage({ role: 'assistant', content: '' })
  store.streaming = true

  await streamChat(
    { session_id: store.sessionId, message: text },
    {
      onToken: (t) => store.appendToLast(t),
      onDone: () => (store.streaming = false),
      onError: () => {
        store.appendToLast('（连接出错，请稍后重试）')
        store.streaming = false
      },
    },
  )
}
</script>

<style scoped>
.chat-page {
  display: flex;
  flex-direction: column;
  height: 100vh;
  max-width: 720px;
  margin: 0 auto;
  border-left: 1px solid #eee;
  border-right: 1px solid #eee;
}
.chat-header {
  padding: 16px;
  font-weight: 600;
  background: #409eff;
  color: #fff;
}
.chat-body {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
  background: #f7f8fa;
}
.quick-actions {
  padding: 8px 16px;
  display: flex;
  gap: 8px;
}
.chat-input {
  display: flex;
  gap: 8px;
  padding: 12px 16px;
  border-top: 1px solid #eee;
  align-items: flex-end;
}
</style>
