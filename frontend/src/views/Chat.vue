<template>
  <div class="chat-page">
    <header class="chat-header">🛒 SmartCS 智能客服</header>

    <div class="chat-body">
      <ChatBubble
        v-for="(m, i) in store.messages"
        :key="i"
        :role="m.role"
        :content="m.content"
        :products="m.products"
      />
      <div v-if="store.toolStatus" class="tool-status">
        <el-icon><Loading /></el-icon>
        {{ store.toolStatus }}
      </div>
      <TypingIndicator v-if="store.streaming && !store.toolStatus" />
    </div>

    <div class="quick-actions">
      <el-button size="small" @click="quick('我要查订单')">查订单</el-button>
      <el-button size="small" @click="quick('我要退货')">我要退货</el-button>
      <el-button size="small" @click="quick('有什么优惠')">最新优惠</el-button>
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
        @keydown.shift.enter.prevent.stop=""
      />
      <el-button type="primary" :loading="store.streaming" @click="send">发送</el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useChatStore } from '@/stores/chat'
import { streamChat } from '@/api/chat'
import { mockStreamChat } from '@/api/chat.mock'
import ChatBubble from '@/components/ChatBubble.vue'
import TypingIndicator from '@/components/TypingIndicator.vue'
import { Loading } from '@element-plus/icons-vue'

const store = useChatStore()
const input = ref('')
const useMock = ref(false) // 接入真实后端 Agent（集成联调已通过）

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
  store.clearToolStatus()

  // 开发阶段优先使用 Mock 数据
  if (useMock.value) {
    await mockStreamChat(
      { session_id: store.sessionId, message: text },
      {
        onThinking: (t) => {
          store.setToolStatus(t)
          store.appendToLast(`\n\n**${t}**\n`)
        },
        onToolCall: (t) => {
          store.setToolStatus(t)
          store.appendToLast(`\n\n> 🛠️ ${t}\n`)
        },
        onToken: (t) => {
          store.clearToolStatus()
          store.appendToLast(t)
        },
        onRecommend: (data) => {
          store.clearToolStatus()
          if (Array.isArray(data)) {
            store.addProducts(data as any[])
          }
        },
        onDone: () => {
          store.clearToolStatus()
          store.streaming = false
        },
        onError: (err) => {
          store.clearToolStatus()
          store.appendToLast('（连接出错，请稍后重试）')
          store.streaming = false
          console.error('Chat stream error:', err)
        },
      },
    )
    return
  }

  // 生产环境使用真实 API
  await streamChat(
    { session_id: store.sessionId, message: text },
    {
      onThinking: (t) => {
        store.setToolStatus(t)
        store.appendToLast(`\n\n**${t}**\n`)
      },
      onToolCall: (t) => {
        store.setToolStatus(t)
        store.appendToLast(`\n\n> 🛠️ ${t}\n`)
      },
      onToken: (t) => {
        store.clearToolStatus()
        store.appendToLast(t)
      },
      onRecommend: (data) => {
        store.clearToolStatus()
        if (Array.isArray(data)) {
          store.addProducts(data as any[])
        }
      },
      onDone: () => {
        store.clearToolStatus()
        store.streaming = false
      },
      onError: (err) => {
        store.clearToolStatus()
        if (typeof err === 'string' && err.includes('重连中')) {
          store.setToolStatus(err)
        } else {
          store.appendToLast('（连接出错，请稍后重试）')
          store.streaming = false
          console.error('Chat stream error:', err)
        }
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
.tool-status {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  background: #fff;
  border: 1px solid #ebeef5;
  border-radius: 8px;
  color: #909399;
  font-size: 14px;
  margin-bottom: 12px;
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
