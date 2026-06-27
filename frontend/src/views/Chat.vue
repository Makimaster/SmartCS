<template>
  <div class="layout">
    <!-- ====== 左栏：会话列表 ====== -->
    <aside class="left-panel">
      <div class="panel-header">
        <span>会话列表</span>
        <button class="btn-new-session" @click="newSession">新会话</button>
      </div>
      <div class="session-list">
        <div
          v-for="s in sessions"
          :key="s.id"
          :class="['session-item', { active: s.id === activeSessionId }]"
          @click="switchSession(s.id)"
        >
          <div class="session-top">
            <div class="session-title">{{ s.title }}</div>
            <button class="session-delete" @click.stop="deleteSession(s.id)">删除</button>
          </div>
          <div class="session-preview">{{ s.lastMsg || '新会话' }}</div>
          <div class="session-time">{{ s.time }}</div>
        </div>
        <el-empty v-if="!sessions.length" description="点击「新会话」开始" :image-size="40" />
      </div>
      <div class="panel-footer">
        <span class="user-phone">{{ store.userPhone }}</span>
        <button class="btn-logout" @click="doLogout">退出</button>
      </div>
    </aside>

    <!-- ====== 中栏：聊天 ====== -->
    <main class="center-panel">
      <header class="chat-header">
        <span class="header-logo">SMARTCS</span>
        <span class="header-sub">智能客服</span>
        <span class="header-tag">AI 助手</span>
      </header>

      <div class="chat-body" ref="bodyRef">
        <div v-if="!activeSessionId" class="chat-placeholder">
          点击左侧「新会话」开始咨询
        </div>
        <template v-else>
          <ChatBubble
            v-for="(m, i) in currentMessages"
            :key="i"
            :role="m.role"
            :content="m.content"
            :products="m.products"
            :alternatives="m.alternatives"
          />
          <div v-if="store.toolStatus" class="tool-status">
            <el-icon class="is-loading"><Loading /></el-icon>
            {{ store.toolStatus }}
          </div>
          <TypingIndicator v-if="store.streaming && !store.toolStatus" />
        </template>
      </div>

      <div class="chat-input" v-if="activeSessionId">
        <div class="quick-row">
          <button class="quick-btn" @click="quick('我要查订单')">查订单</button>
          <button class="quick-btn" @click="quick('我要退货')">我要退货</button>
          <button class="quick-btn" @click="quick('有什么优惠活动')">查优惠</button>
          <button class="quick-btn" @click="quick('我想要推荐商品')">推荐商品</button>
        </div>
        <div class="input-row">
          <el-input
            v-model="input"
            placeholder="输入消息，Enter 发送"
            type="textarea" :rows="1" resize="none"
            :disabled="store.streaming"
            class="msg-input"
            @keydown.enter.exact.prevent="send"
            @keydown.shift.enter.prevent.stop=""
          />
          <button
            class="btn-send"
            :disabled="store.streaming || !input.trim()"
            @click="send"
          >
            <el-icon v-if="!store.streaming"><Promotion /></el-icon>
            <el-icon v-else class="is-loading"><Loading /></el-icon>
          </button>
        </div>
      </div>
    </main>

    <!-- ====== 右栏：订单 ====== -->
    <aside class="right-panel">
      <div class="panel-header">我的订单</div>
      <div class="order-list">
        <div v-if="orderLoading" style="text-align:center;padding:20px;"><el-icon class="is-loading"><Loading /></el-icon></div>
        <template v-else-if="orders.length">
          <div v-for="o in orders" :key="o.order_id" class="order-card" @click="askAboutOrder(o.order_id)">
            <div class="order-top">
              <span class="order-id">#{{ o.order_id }}</span>
              <span :class="['order-status', statusClass(o.status)]">{{ o.status }}</span>
            </div>
            <div class="order-amount">¥{{ o.total_amount?.toFixed(2) || '0.00' }}</div>
            <div class="order-time">{{ formatDate(o.created_at) }}</div>
            <div class="order-items" v-if="o.items?.length">
              <span v-for="it in o.items.slice(0,3)" :key="it.product_id" class="order-item-tag">{{ it.name }}</span>
            </div>
            <div class="order-actions">
              <button class="order-action-btn" @click.stop="quick('帮我查一下订单 #' + o.order_id)">咨询</button>
              <button class="order-action-btn" @click.stop="quick('订单号'+o.order_id+'，我要退货')">退货</button>
            </div>
          </div>
        </template>
        <el-empty v-else description="暂无订单" :image-size="50" />
      </div>
    </aside>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, nextTick, onMounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useChatStore, type ChatMessage } from '@/stores/chat'
import { streamChat } from '@/api/chat'
import { businessApi } from '@/api/business'
import ChatBubble from '@/components/ChatBubble.vue'
import TypingIndicator from '@/components/TypingIndicator.vue'
import { Loading, Promotion } from '@element-plus/icons-vue'

const router = useRouter()
const store = useChatStore()
const input = ref('')
const bodyRef = ref<HTMLElement | null>(null)
const orders = ref<any[]>([])
const orderLoading = ref(false)

// 会话管理
interface Session {
  id: string
  title: string
  lastMsg: string
  time: string
}
const sessions = ref<Session[]>(loadSessions())
const activeSessionId = ref(sessions.value[0]?.id || '')
const messageMap = ref<Record<string, ChatMessage[]>>(loadMessageMap())

const currentMessages = computed(() => messageMap.value[activeSessionId.value] || [])

function loadSessions(): Session[] {
  try { return JSON.parse(localStorage.getItem(`smartcs_sessions_${store.userPhone}`) || '[]') } catch { return [] }
}
function loadMessageMap(): Record<string, ChatMessage[]> {
  try { return JSON.parse(localStorage.getItem(`smartcs_msgs_${store.userPhone}`) || '{}') } catch { return {} }
}
function saveState() {
  localStorage.setItem(`smartcs_sessions_${store.userPhone}`, JSON.stringify(sessions.value))
  localStorage.setItem(`smartcs_msgs_${store.userPhone}`, JSON.stringify(messageMap.value))
}

function scrollToBottom(behavior: ScrollBehavior = 'smooth') {
  nextTick(() => {
    bodyRef.value?.scrollTo({ top: bodyRef.value.scrollHeight, behavior })
  })
}

function newSession() {
  const id = `s-${Date.now()}`
  sessions.value.unshift({ id, title: `会话 ${sessions.value.length + 1}`, lastMsg: '', time: '' })
  messageMap.value[id] = []
  activeSessionId.value = id
  saveState()
  scrollToBottom('auto')
}

function switchSession(id: string) {
  activeSessionId.value = id
  scrollToBottom('auto')
}

function deleteSession(id: string) {
  const index = sessions.value.findIndex(s => s.id === id)
  if (index < 0) return
  sessions.value.splice(index, 1)
  delete messageMap.value[id]
  if (activeSessionId.value === id) {
    activeSessionId.value = sessions.value[Math.min(index, sessions.value.length - 1)]?.id || ''
  }
  if (!sessions.value.length) newSession()
  saveState()
  scrollToBottom('auto')
}

function doLogout() {
  store.logout()
  router.push('/')
}

// 订单
onMounted(loadOrders)
async function loadOrders() {
  orderLoading.value = true
  try {
    const res = await businessApi.queryOrders(store.userPhone)
    const data = (res as any)?.orders || (res as any)?.data?.orders || []
    const full = await Promise.all(data.map(async (o: any) => {
      try { return (await businessApi.getOrder(o.order_id)) || o } catch { return o }
    }))
    orders.value = full
  } catch { orders.value = [] }
  orderLoading.value = false
}

function statusClass(s: string) {
  return { '已发货': 's-shipped', '已完成': 's-done', '待付款': 's-pay', '已取消': 's-cancel', '已付款': 's-paid' }[s] || ''
}
function formatDate(d: string) { return d ? new Date(d).toLocaleDateString('zh-CN') : '' }
function askAboutOrder(id: number) { quick(`帮我查一下订单 #${id}`) }

function quick(text: string) {
  input.value = text
  send()
}

function send() {
  const text = input.value.trim()
  if (!text || store.streaming || !activeSessionId.value) return
  input.value = ''

  // 确保有活跃会话
  if (!activeSessionId.value) newSession()
  messageMap.value[activeSessionId.value] = messageMap.value[activeSessionId.value] || []
  messageMap.value[activeSessionId.value].push({ role: 'user', content: text } as any)
  messageMap.value[activeSessionId.value].push({ role: 'assistant', content: '' } as any)

  // 更新会话摘要
  const s = sessions.value.find(c => c.id === activeSessionId.value)
  if (s) { s.lastMsg = text.slice(0, 18); s.time = new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' }); s.title = text.includes('订单') ? '订单咨询' : text.includes('退货') ? '售后处理' : s.title }
  saveState()

  store.streaming = true
  store.clearToolStatus()
  scrollToBottom()

  streamChat({ session_id: `msg-${activeSessionId.value}`, message: text, user_id: store.userPhone }, {
    onThinking: (t) => { store.setToolStatus(t); appendMsg(`\n\n**${t}**\n`) },
    onToolCall: (t) => { store.setToolStatus(t) },
    onToken: (t) => { store.clearToolStatus(); appendMsg(t) },
    onRecommend: (data) => {
      store.clearToolStatus()
      const prods = Array.isArray(data) ? data : (data as any)?.products
      const alternatives = Array.isArray(data) ? [] : (data as any)?.alternatives
      const requestId = Array.isArray(data) ? '' : String((data as any)?.request_id || '')
      const strategy = Array.isArray(data) ? 'semantic' : ((data as any)?.strategy || 'semantic')
      const mapProduct = (p: any, index: number, isAlternative = false) => ({
        id: String(p.id || p.product_id),
        name: p.name,
        price: p.price,
        image: p.image || p.image_url || '',
        tags: p.tags || [],
        requestId,
        strategy,
        position: index + 1,
        isAlternative,
      })
      const arr = messageMap.value[activeSessionId.value]
      const last = arr?.[arr.length - 1]
      if (Array.isArray(prods)) {
        if (last?.role === 'assistant') last.products = prods.map((p, index) => mapProduct(p, index))
      }
      if (Array.isArray(alternatives)) {
        if (last?.role === 'assistant') last.alternatives = alternatives.map((p, index) => mapProduct(p, index, true))
      }
    },
    onDone: () => { store.clearToolStatus(); store.streaming = false; saveState() },
    onError: () => { store.clearToolStatus(); appendMsg('（连接出错）'); store.streaming = false; saveState() },
  })
}

function appendMsg(text: string) {
  const arr = messageMap.value[activeSessionId.value]
  const last = arr?.[arr.length - 1]
  if (last?.role === 'assistant') last.content += text
  scrollToBottom()
}

// 如果没有会话，自动创建一个
if (!sessions.value.length) newSession()

onMounted(() => {
  scrollToBottom('auto')
})

watch(currentMessages, () => {
  scrollToBottom()
}, { deep: true })
</script>

<style scoped>
.layout {
  display: flex;
  height: 100vh;
  background: #f1efe8;
  font-family:
    'Sarasa Gothic SC',
    'Source Han Sans SC',
    'PingFang SC',
    'Microsoft YaHei',
    -apple-system,
    sans-serif;
}

/* ====== 左栏 ====== */
.left-panel {
  width: 240px;
  flex-shrink: 0;
  background: #fff;
  border-right: 1px solid #e5e0da;
  display: flex;
  flex-direction: column;
}
.panel-header {
  padding: 12px 14px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-weight: 600;
  font-size: 14px;
  color: #4a1b0c;
  border-bottom: 1px solid #f0ede8;
}
.btn-new-session {
  padding: 5px 14px;
  font-size: 12px;
  font-weight: 500;
  color: #993c1d;
  background: #fff;
  border: 1px solid #993c1d;
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.15s;
}
.btn-new-session:hover {
  background: #993c1d;
  color: #fff;
}

.session-list {
  flex: 1;
  overflow-y: auto;
}
.session-item {
  position: relative;
  padding: 12px 14px;
  cursor: pointer;
  border-bottom: 1px solid #f5f2ee;
  transition: background 0.15s;
  border-left: 3px solid transparent;
}
.session-item:hover {
  background: #faf8f5;
}
.session-item.active {
  background: #faece7;
  border-left-color: #993c1d;
}
.session-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.session-title {
  font-size: 14px;
  font-weight: 500;
  color: #4a1b0c;
  margin-bottom: 4px;
}
.session-delete {
  opacity: 0;
  flex-shrink: 0;
  padding: 2px 6px;
  font-size: 11px;
  color: #c0b8ae;
  background: none;
  border: none;
  cursor: pointer;
  border-radius: 3px;
}
.session-item:hover .session-delete {
  opacity: 1;
}
.session-delete:hover {
  color: #d85a30;
  background: #faece7;
}
.session-preview {
  font-size: 12px;
  color: #b4b2a9;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.session-time {
  font-size: 11px;
  color: #c4c0b8;
  margin-top: 2px;
}
.panel-footer {
  padding: 10px 14px;
  border-top: 1px solid #f0ede8;
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 13px;
  color: #4a1b0c;
}
.btn-logout {
  padding: 4px 10px;
  font-size: 12px;
  color: #b4b2a9;
  background: none;
  border: none;
  cursor: pointer;
  border-radius: 4px;
}
.btn-logout:hover {
  color: #d85a30;
}

/* ====== 中栏 ====== */
.center-panel {
  flex: 1;
  display: flex;
  flex-direction: column;
  background: #fff;
  border-right: 1px solid #e5e0da;
}
.chat-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 16px;
  background: #fff;
  border-bottom: 1px solid #f0ede8;
  flex-shrink: 0;
}
.header-logo {
  font-weight: 800;
  font-size: 16px;
  color: #993c1d;
  letter-spacing: 1px;
}
.header-sub {
  font-size: 13px;
  color: #888780;
}
.header-tag {
  font-size: 11px;
  padding: 2px 8px;
  background: #f5c4b3;
  color: #993c1d;
  border-radius: 10px;
  font-weight: 500;
}
.chat-placeholder {
  padding: 60px 20px;
  text-align: center;
  color: #b4b2a9;
  font-size: 14px;
}
.chat-body {
  flex: 1;
  overflow-y: auto;
  padding: 16px;
  background: #faf8f5;
}
.quick-row {
  display: flex;
  gap: 8px;
  padding-bottom: 8px;
  flex-wrap: wrap;
}
.quick-btn {
  padding: 5px 14px;
  font-size: 12px;
  color: #5f5e5a;
  background: #f5f3ef;
  border: none;
  border-radius: 14px;
  cursor: pointer;
  transition: all 0.15s;
}
.quick-btn:hover {
  background: #faece7;
  color: #993c1d;
}
.tool-status {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  background: #faece7;
  border-radius: 8px;
  color: #993c1d;
  font-size: 13px;
}
.chat-input {
  padding: 8px 16px 12px;
  border-top: 1px solid #f0ede8;
  flex-shrink: 0;
  background: #fff;
}
.input-row {
  display: flex;
  gap: 10px;
  align-items: flex-end;
}
.msg-input {
  flex: 1;
}
.msg-input :deep(.el-textarea__inner) {
  background: #faf8f5;
  border: 1px solid #e5e0da;
  border-radius: 10px;
  padding: 10px 14px;
  font-size: 14px;
  color: #4a1b0c;
  resize: none;
  line-height: 1.5;
}
.msg-input :deep(.el-textarea__inner):focus {
  border-color: #d85a30;
  background: #fff;
}
.msg-input :deep(.el-textarea__inner)::placeholder {
  color: #c4c0b8;
}
.btn-send {
  width: 42px;
  height: 42px;
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: #d85a30;
  color: #fff;
  border: none;
  border-radius: 50%;
  cursor: pointer;
  font-size: 18px;
  transition: background 0.15s;
}
.btn-send:hover:not(:disabled) {
  background: #c44d28;
}
.btn-send:disabled {
  background: #e5e0da;
  color: #c4c0b8;
  cursor: not-allowed;
}

/* ====== 右栏 ====== */
.right-panel {
  width: 300px;
  flex-shrink: 0;
  background: #fff;
  display: flex;
  flex-direction: column;
}
.right-panel .panel-header {
  padding: 12px 16px;
  font-weight: 600;
  border-bottom: 1px solid #f0ede8;
}
.order-list {
  flex: 1;
  overflow-y: auto;
  padding: 8px;
}
.order-card {
  padding: 12px;
  margin-bottom: 8px;
  border: 1px solid #f0ede8;
  border-radius: 8px;
  cursor: pointer;
  transition: border-color 0.15s;
}
.order-card:hover {
  border-color: #d85a30;
}
.order-top {
  display: flex;
  justify-content: space-between;
  margin-bottom: 4px;
}
.order-id {
  font-weight: 600;
  color: #4a1b0c;
}
.order-amount {
  font-size: 18px;
  font-weight: 700;
  color: #993c1d;
  margin: 4px 0;
}
.order-time {
  font-size: 12px;
  color: #b4b2a9;
  margin-bottom: 6px;
}
.order-items {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-bottom: 8px;
}
.order-item-tag {
  font-size: 11px;
  padding: 2px 6px;
  background: #f5f3ef;
  border-radius: 3px;
  color: #5f5e5a;
}
.order-actions {
  display: flex;
  gap: 8px;
}
.order-action-btn {
  padding: 4px 0;
  font-size: 12px;
  color: #b4b2a9;
  background: none;
  border: none;
  cursor: pointer;
  transition: color 0.15s;
}
.order-action-btn:hover {
  color: #d85a30;
}
.order-status {
  font-size: 12px;
  padding: 1px 6px;
  border-radius: 4px;
}
.s-shipped { background: #e6f7ff; color: #1890ff; }
.s-done { background: #f6ffed; color: #52c41a; }
.s-pay { background: #fff7e6; color: #fa8c16; }
.s-cancel { background: #fff1f0; color: #ff4d4f; }
.s-paid { background: #f6ffed; color: #52c41a; }
</style>