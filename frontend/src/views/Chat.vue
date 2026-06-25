<template>
  <div class="chat-page">
    <header class="chat-header">
      <div class="header-left">
        <div class="avatar">🤖</div>
        <div>
          <div class="header-title">SmartCS 智能客服</div>
          <div class="header-subtitle">在线 · 已接入人工辅助</div>
        </div>
      </div>
      <div class="header-right">
        <span class="badge">AI</span>
      </div>
    </header>

    <div class="chat-body" ref="bodyRef">
      <div v-if="store.messages.length === 0" class="welcome">
        <div class="welcome-icon">🛒</div>
        <div class="welcome-title">您好！我是小智</div>
        <div class="welcome-desc">我可以帮您查订单、退换货、推荐商品，随时问我～</div>
      </div>

      <ChatBubble
        v-for="(m, i) in store.messages"
        :key="i"
        :role="m.role"
        :content="m.content"
        :products="m.products"
      />
      <div v-if="store.toolStatus" class="tool-status">
        <el-icon class="is-loading"><Loading /></el-icon>
        {{ store.toolStatus }}
      </div>
      <TypingIndicator v-if="store.streaming && !store.toolStatus" />
    </div>

    <div class="quick-actions" v-if="store.messages.length === 0">
      <button class="quick-btn" @click="quick('我要查订单')">📦 查订单</button>
      <button class="quick-btn" @click="quick('我要退货')">🔄 我要退货</button>
      <button class="quick-btn" @click="quick('有什么推荐')">🎁 商品推荐</button>
    </div>

    <div class="chat-input">
      <div class="input-wrapper">
        <textarea
          v-model="input"
          :rows="1"
          placeholder="请输入您的问题..."
          :disabled="store.streaming"
          @keydown.enter.exact.prevent="send"
          @keydown.shift.enter.prevent.stop=""
          @input="autoResize"
        ></textarea>
        <button class="send-btn" :class="{ active: input.trim() }" :disabled="!input.trim() || store.streaming" @click="send">
          <svg v-if="!store.streaming" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 2L11 13M22 2l-7 20-4-9-9-4 20-7z"/></svg>
          <el-icon v-else class="is-loading"><Loading /></el-icon>
        </button>
      </div>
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
const bodyRef = ref<HTMLElement | null>(null)
const useMock = ref(false)

function autoResize(e: Event) {
  const el = e.target as HTMLTextAreaElement
  el.style.height = 'auto'
  el.style.height = Math.min(el.scrollHeight, 120) + 'px'
}

function quick(text: string) {
  input.value = text
  send()
}

function send() {
  const text = input.value.trim()
  if (!text || store.streaming) return
  input.value = ''
  store.pushMessage({ role: 'user', content: text })
  store.pushMessage({ role: 'assistant', content: '' })
  store.streaming = true
  store.clearToolStatus()

  setTimeout(() => {
    bodyRef.value?.scrollTo({ top: bodyRef.value.scrollHeight, behavior: 'smooth' })
  }, 50)

  if (useMock.value) {
    mockStreamChat(
      { session_id: store.sessionId, message: text },
      {
        onThinking: (t) => { store.setToolStatus(t); store.appendToLast(`\n\n**${t}**\n`) },
        onToolCall: (t) => { store.setToolStatus(t) },
        onToken: (t) => { store.clearToolStatus(); store.appendToLast(t) },
        onRecommend: (data) => { store.clearToolStatus(); const prods = Array.isArray(data) ? data : (data as any)?.products; if (Array.isArray(prods)) store.addProducts(prods as any[]) },
        onDone: () => { store.clearToolStatus(); store.streaming = false },
        onError: (err) => { store.clearToolStatus(); store.appendToLast('（连接出错）'); store.streaming = false; console.error(err) },
      },
    )
    return
  }

  streamChat(
    { session_id: store.sessionId, message: text },
    {
      onThinking: (t) => { store.setToolStatus(t); store.appendToLast(`\n\n**${t}**\n`) },
      onToolCall: (t) => { store.setToolStatus(t) },
      onToken: (t) => { store.clearToolStatus(); store.appendToLast(t) },
      onRecommend: (data) => { store.clearToolStatus(); const prods = Array.isArray(data) ? data : (data as any)?.products; if (Array.isArray(prods)) store.addProducts(prods as any[]) },
      onDone: () => { store.clearToolStatus(); store.streaming = false },
      onError: () => { store.clearToolStatus(); store.appendToLast('（连接出错，请稍后重试）'); store.streaming = false },
    },
  )
}
</script>

<style scoped>
.chat-page {
  display: flex;
  flex-direction: column;
  height: 100vh;
  max-width: 800px;
  margin: 0 auto;
  background: #f5f7fa;
}

/* ===== 头部 ===== */
.chat-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 20px;
  background: linear-gradient(135deg, #409eff 0%, #337ecc 100%);
  color: #fff;
  flex-shrink: 0;
}
.header-left {
  display: flex;
  align-items: center;
  gap: 12px;
}
.avatar {
  width: 40px;
  height: 40px;
  border-radius: 50%;
  background: rgba(255,255,255,0.2);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 22px;
}
.header-title {
  font-size: 16px;
  font-weight: 600;
}
.header-subtitle {
  font-size: 12px;
  opacity: 0.8;
  margin-top: 2px;
}
.badge {
  font-size: 11px;
  background: rgba(255,255,255,0.25);
  padding: 2px 10px;
  border-radius: 10px;
  font-weight: 600;
  letter-spacing: 0.5px;
}

/* ===== 消息区 ===== */
.chat-body {
  flex: 1;
  overflow-y: auto;
  padding: 20px;
  background: #f5f7fa;
}
.chat-body::-webkit-scrollbar {
  width: 4px;
}
.chat-body::-webkit-scrollbar-thumb {
  background: #dcdfe6;
  border-radius: 2px;
}

/* ===== 欢迎区域 ===== */
.welcome {
  text-align: center;
  padding: 60px 20px 40px;
}
.welcome-icon {
  font-size: 56px;
  margin-bottom: 16px;
}
.welcome-title {
  font-size: 20px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 8px;
}
.welcome-desc {
  font-size: 14px;
  color: #909399;
  line-height: 1.6;
}

/* ===== 工具调用状态 ===== */
.tool-status {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  background: #ecf5ff;
  border: 1px solid #d9ecff;
  border-radius: 8px;
  color: #409eff;
  font-size: 13px;
  margin-bottom: 12px;
}

/* ===== 快捷操作 ===== */
.quick-actions {
  display: flex;
  justify-content: center;
  gap: 10px;
  padding: 0 20px 16px;
  flex-shrink: 0;
}
.quick-btn {
  padding: 8px 18px;
  border: 1px solid #e4e7ed;
  border-radius: 20px;
  background: #fff;
  color: #606266;
  font-size: 13px;
  cursor: pointer;
  transition: all 0.2s;
  white-space: nowrap;
}
.quick-btn:hover {
  border-color: #409eff;
  color: #409eff;
  background: #ecf5ff;
}

/* ===== 输入区 ===== */
.chat-input {
  padding: 12px 20px 20px;
  background: #fff;
  border-top: 1px solid #e4e7ed;
  flex-shrink: 0;
}
.input-wrapper {
  display: flex;
  align-items: flex-end;
  gap: 10px;
  background: #f5f7fa;
  border: 1px solid #e4e7ed;
  border-radius: 12px;
  padding: 8px 8px 8px 16px;
  transition: border-color 0.2s;
}
.input-wrapper:focus-within {
  border-color: #409eff;
  box-shadow: 0 0 0 2px rgba(64,158,255,0.15);
}
.input-wrapper textarea {
  flex: 1;
  border: none;
  outline: none;
  background: transparent;
  font-size: 14px;
  color: #303133;
  resize: none;
  font-family: inherit;
  line-height: 1.5;
  max-height: 120px;
}
.input-wrapper textarea::placeholder {
  color: #c0c4cc;
}
.send-btn {
  width: 36px;
  height: 36px;
  border-radius: 10px;
  border: none;
  background: #e4e7ed;
  color: #fff;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.2s;
  flex-shrink: 0;
}
.send-btn.active {
  background: #409eff;
}
.send-btn.active:hover {
  background: #337ecc;
}
.send-btn:disabled {
  cursor: not-allowed;
}
</style>
