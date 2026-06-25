<template>
  <div class="layout">
    <!-- ====== 左栏：会话列表 ====== -->
    <aside class="left-panel">
      <div class="panel-header">
        <span>会话列表</span>
        <el-button size="small" type="primary" @click="newSession">新会话</el-button>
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
            <el-button
              class="session-delete"
              size="small"
              text
              type="danger"
              @click.stop="deleteSession(s.id)"
            >
              删除
            </el-button>
          </div>
          <div class="session-preview">{{ s.lastMsg || '新会话' }}</div>
          <div class="session-time">{{ s.time }}</div>
        </div>
        <el-empty v-if="!sessions.length" description="点击「新会话」开始" :image-size="40" />
      </div>
      <div class="panel-footer">
        <span class="user-phone">📱 {{ store.userPhone }}</span>
        <el-button size="small" text @click="doLogout">退出</el-button>
      </div>
    </aside>

    <!-- ====== 中栏：聊天 ====== -->
    <main class="center-panel">
      <header class="chat-header">
        <span class="header-logo">SmartCS</span>
        <span class="header-sub">智能客服</span>
        <el-tag size="small" type="info">AI 助手</el-tag>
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
          <el-button size="small" @click="quick('我要查订单')">📦 查订单</el-button>
          <el-button size="small" @click="quick('我要退货')">🔄 我要退货</el-button>
          <el-button size="small" @click="quick('有什么优惠活动')">🎁 查优惠</el-button>
          <el-button size="small" @click="quick('我想要推荐商品')">🛍️ 推荐商品</el-button>
        </div>
        <div class="input-row">
          <el-input
            v-model="input"
            placeholder="Shift+Enter换行，Enter发送"
            type="textarea" :rows="1" resize="none"
            :disabled="store.streaming"
            @keydown.enter.exact.prevent="send"
            @keydown.shift.enter.prevent.stop=""
          />
          <el-button type="primary" :loading="store.streaming" @click="send">发送</el-button>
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
              <el-button size="small" @click.stop="quick('帮我查一下订单 #' + o.order_id)">咨询</el-button>
              <el-button size="small" type="warning" @click.stop="quick('订单号'+o.order_id+'，我要退货')">退货</el-button>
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
import { Loading } from '@element-plus/icons-vue'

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
      if (Array.isArray(prods)) {
        const arr = messageMap.value[activeSessionId.value]
        const last = arr?.[arr.length - 1]
        if (last?.role === 'assistant') last.products = prods.map((p: any) => ({ id: p.id || p.product_id, name: p.name, price: p.price, image: p.image || p.image_url || '', tags: p.tags || [] }))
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
.layout { display: flex; height: 100vh; background: #f5f6fa; }

/* ====== 左栏 ====== */
.left-panel {
  width: 240px; flex-shrink: 0; background: #fff; border-right: 1px solid #e8e8e8;
  display: flex; flex-direction: column;
}
.panel-header { padding: 12px; display: flex; justify-content: space-between; align-items: center; font-weight: 600; border-bottom: 1px solid #f0f0f0; }
.session-list { flex: 1; overflow-y: auto; }
.session-item {
  padding: 12px; cursor: pointer; border-bottom: 1px solid #f5f5f5; transition: background 0.15s;
}
.session-item:hover, .session-item.active { background: #f0f5ff; }
.session-top { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.session-title { font-size: 14px; font-weight: 500; color: #303133; margin-bottom: 4px; }
.session-delete { opacity: 0; flex-shrink: 0; }
.session-item:hover .session-delete { opacity: 1; }
.session-preview { font-size: 12px; color: #909399; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.session-time { font-size: 11px; color: #c0c4cc; margin-top: 2px; }
.panel-footer { padding: 10px 12px; border-top: 1px solid #f0f0f0; display: flex; justify-content: space-between; align-items: center; font-size: 13px; }

/* ====== 中栏 ====== */
.center-panel { flex: 1; display: flex; flex-direction: column; background: #fff; border-right: 1px solid #e8e8e8; }
.chat-header { display: flex; align-items: center; gap: 8px; padding: 12px 16px; background: #fff; border-bottom: 1px solid #f0f0f0; flex-shrink: 0; }
.header-logo { font-weight: 700; font-size: 16px; color: #e60012; }
.header-sub { font-size: 13px; color: #666; }
.chat-placeholder { padding: 60px 20px; text-align: center; color: #909399; font-size: 14px; }
.chat-body { flex: 1; overflow-y: auto; padding: 16px; background: #f5f6fa; }
.quick-row { display: flex; gap: 8px; padding-bottom: 8px; flex-wrap: wrap; }
.tool-status { display: flex; align-items: center; gap: 8px; padding: 8px 12px; background: #ecf5ff; border-radius: 8px; color: #409eff; font-size: 13px; }
.chat-input { padding: 8px 16px 12px; border-top: 1px solid #f0f0f0; flex-shrink: 0; background: #fff; }
.input-row { display: flex; gap: 8px; align-items: flex-end; }
.input-row :first-child { flex: 1; }

/* ====== 右栏 ====== */
.right-panel { width: 300px; flex-shrink: 0; background: #fff; display: flex; flex-direction: column; }
.right-panel .panel-header { padding: 12px 16px; font-weight: 600; border-bottom: 1px solid #f0f0f0; }
.order-list { flex: 1; overflow-y: auto; padding: 8px; }
.order-card {
  padding: 12px; margin-bottom: 8px; border: 1px solid #f0f0f0; border-radius: 8px;
  cursor: pointer; transition: border-color 0.15s;
}
.order-card:hover { border-color: #409eff; }
.order-top { display: flex; justify-content: space-between; margin-bottom: 4px; }
.order-id { font-weight: 600; color: #303133; }
.order-amount { font-size: 18px; font-weight: 700; color: #e60012; margin: 4px 0; }
.order-time { font-size: 12px; color: #999; margin-bottom: 6px; }
.order-items { display: flex; flex-wrap: wrap; gap: 4px; margin-bottom: 8px; }
.order-item-tag { font-size: 11px; padding: 2px 6px; background: #f5f5f5; border-radius: 3px; }
.order-actions { display: flex; gap: 6px; }
.order-status { font-size: 12px; padding: 1px 6px; border-radius: 4px; }
.s-shipped { background: #e6f7ff; color: #1890ff; }
.s-done { background: #f6ffed; color: #52c41a; }
.s-pay { background: #fff7e6; color: #fa8c16; }
.s-cancel { background: #fff1f0; color: #ff4d4f; }
.s-paid { background: #f6ffed; color: #52c41a; }
</style>
