<template>
  <div class="layout">
    <!-- ====== 左栏：消息列表 ====== -->
    <aside class="left-panel">
      <div class="panel-header">
        <el-input v-model="searchPhone" placeholder="搜索手机号" size="small" clearable />
      </div>
      <div class="contact-list">
        <div
          v-for="c in contacts"
          :key="c.phone"
          :class="['contact-item', { active: c.phone === activePhone }]"
          @click="switchContact(c.phone)"
        >
          <div class="contact-avatar">{{ c.phone.slice(-2) }}</div>
          <div class="contact-info">
            <div class="contact-name">{{ c.phone }}</div>
            <div class="contact-msg">{{ c.lastMsg }}</div>
          </div>
          <div class="contact-time">{{ c.time }}</div>
        </div>
        <el-empty v-if="!contacts.length" description="暂无消息" :image-size="40" />
      </div>
    </aside>

    <!-- ====== 中栏：聊天主区 ====== -->
    <main class="center-panel">
      <header class="chat-header">
        <span class="header-logo">SmartCS</span>
        <span class="header-sub">智能客服</span>
        <el-tag size="small" type="info" class="header-tag">AI 助手</el-tag>
        <span class="header-status">接入中</span>
      </header>

      <div class="chat-body" ref="bodyRef">
        <div v-if="!activePhone" class="chat-placeholder">
          请先在左侧选择或输入手机号开始咨询
        </div>

        <template v-else>
          <div class="quick-row">
            <el-button size="small" @click="quick('我要查订单')">📦 查订单</el-button>
            <el-button size="small" @click="quick('我要退货')">🔄 我要退货</el-button>
            <el-button size="small" @click="quick('有什么推荐')">🎁 查优惠</el-button>
            <el-button size="small" @click="quick('怎么退货')">❓ 售后政策</el-button>
          </div>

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

      <div class="chat-input" v-if="activePhone">
        <div class="input-row">
          <el-input
            v-model="input"
            placeholder="Shift+Enter换行，Enter发送"
            type="textarea"
            :rows="1"
            resize="none"
            :disabled="store.streaming"
            @keydown.enter.exact.prevent="send"
            @keydown.shift.enter.prevent.stop=""
            class="input-field"
          />
          <el-button type="primary" :loading="store.streaming" @click="send" class="send-btn">发送</el-button>
        </div>
      </div>
    </main>

    <!-- ====== 右栏：订单信息 ====== -->
    <aside class="right-panel">
      <div class="panel-header">我的订单</div>
      <div class="order-list" v-if="activePhone">
        <div v-if="orderLoading" style="text-align:center;padding:20px;"><el-icon class="is-loading"><Loading /></el-icon></div>
        <template v-else>
          <div v-for="o in orders" :key="o.order_id" class="order-card" @click="askAboutOrder(o.order_id)">
            <div class="order-top">
              <span class="order-id">#{{ o.order_id }}</span>
              <span :class="['order-status', statusClass(o.status)]">{{ o.status }}</span>
            </div>
            <div class="order-amount">¥{{ o.total_amount.toFixed(2) }}</div>
            <div class="order-time">{{ formatDate(o.created_at) }}</div>
            <div class="order-items" v-if="o.items?.length">
              <span v-for="it in o.items.slice(0, 3)" :key="it.product_id" class="order-item-tag">{{ it.name }}</span>
              <span v-if="o.items.length > 3" class="order-more">+{{ o.items.length - 3 }}</span>
            </div>
            <div class="order-actions">
              <el-button size="small" @click.stop="askAboutOrder(o.order_id)">咨询此单</el-button>
              <el-button size="small" type="warning" @click.stop="quickReturn(o.order_id)">退货</el-button>
            </div>
          </div>
          <el-empty v-if="!orders.length" description="暂无订单" :image-size="50" />
        </template>
      </div>
      <div class="order-list" v-else>
        <el-empty description="输入手机号后查看订单" :image-size="50" />
      </div>
    </aside>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { useChatStore, type ChatMessage } from '@/stores/chat'
import { streamChat } from '@/api/chat'
import { businessApi } from '@/api/business'
import ChatBubble from '@/components/ChatBubble.vue'
import TypingIndicator from '@/components/TypingIndicator.vue'
import { Loading } from '@element-plus/icons-vue'

const store = useChatStore()
const input = ref('')
const bodyRef = ref<HTMLElement | null>(null)
const activePhone = ref(store.userPhone || '')
const orders = ref<any[]>([])
const orderLoading = ref(false)

// 联系人列表（存在本地模拟）
const contacts = ref<{ phone: string; lastMsg: string; time: string }[]>(
  JSON.parse(localStorage.getItem('smartcs_contacts') || '[]')
)

// 每条联系人的消息独立存储
const messageMap = ref<Record<string, ChatMessage[]>>(
  JSON.parse(localStorage.getItem('smartcs_msg_map') || '{}')
)

const searchPhone = ref('')

const currentMessages = computed(() => messageMap.value[activePhone.value] || [])

function statusClass(s: string) {
  const map: Record<string, string> = { '已发货': 's-shipped', '已完成': 's-done', '待付款': 's-pay', '已取消': 's-cancel', '已付款': 's-paid' }
  return map[s] || ''
}

function formatDate(d: string) {
  if (!d) return ''
  return new Date(d).toLocaleDateString('zh-CN')
}

function switchContact(phone: string) {
  activePhone.value = phone
  store.userPhone = phone
  store.isLoggedIn = true
  input.value = ''
  loadOrders()
}

function addContact(phone: string) {
  if (!contacts.value.find(c => c.phone === phone)) {
    contacts.value.push({ phone, lastMsg: '', time: new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' }) })
    saveContacts()
  }
}

function saveContacts() {
  localStorage.setItem('smartcs_contacts', JSON.stringify(contacts.value))
}

function saveMessageMap() {
  localStorage.setItem('smartcs_msg_map', JSON.stringify(messageMap.value))
}

async function loadOrders() {
  if (!activePhone.value) return
  orderLoading.value = true
  try {
    const res = await businessApi.queryOrders(activePhone.value)
    const data = (res as any)?.orders || (res as any)?.data?.orders || []
    // 拉每条订单的详情
    const full = await Promise.all(
      data.map(async (o: any) => {
        try {
          const detail = await businessApi.getOrder(o.order_id)
          return (detail as any) || o
        } catch { return o }
      })
    )
    orders.value = full
  } catch { orders.value = [] }
  orderLoading.value = false
}

function askAboutOrder(orderId: number) {
  quick(`帮我查一下订单 #${orderId}`)
}

function quickReturn(orderId: number) {
  quick(`订单号${orderId}，我要退货`)
}

function quick(text: string) {
  input.value = text
  send()
}

function send() {
  const text = input.value.trim()
  if (!text || store.streaming || !activePhone.value) return
  input.value = ''
  addContact(activePhone.value)

  // 推用户消息
  messageMap.value[activePhone.value] = messageMap.value[activePhone.value] || []
  messageMap.value[activePhone.value].push({ role: 'user', content: text, time: new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' }) } as any)
  messageMap.value[activePhone.value].push({ role: 'assistant', content: '', time: '' } as any)
  saveMessageMap()

  // 更新联系人摘要
  const c = contacts.value.find(c => c.phone === activePhone.value)
  if (c) { c.lastMsg = text.slice(0, 20) + (text.length > 20 ? '…' : ''); c.time = new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' }); saveContacts() }

  store.streaming = true
  store.clearToolStatus()

  setTimeout(() => bodyRef.value?.scrollTo({ top: bodyRef.value.scrollHeight, behavior: 'smooth' }), 50)

  streamChat(
    { session_id: `msg-${activePhone.value}`, message: text },
    {
      onThinking: (t) => { store.setToolStatus(t); appendMsg(`\n\n**${t}**\n`) },
      onToolCall: (t) => { store.setToolStatus(t) },
      onToken: (t) => { store.clearToolStatus(); appendMsg(t) },
      onRecommend: (data) => {
        store.clearToolStatus()
        const prods = Array.isArray(data) ? data : (data as any)?.products
        if (Array.isArray(prods)) {
          const last = messageMap.value[activePhone.value]?.slice(-1)[0]
          if (last && last.role === 'assistant') {
            last.products = prods.map((p: any) => ({
              id: p.id || p.product_id, name: p.name, price: p.price,
              image: p.image || p.image_url || '', tags: p.tags || [],
            }))
          }
        }
      },
      onDone: () => { store.clearToolStatus(); store.streaming = false; saveMessageMap(); loadOrders() },
      onError: () => { store.clearToolStatus(); appendMsg('（连接出错，请稍后重试）'); store.streaming = false; saveMessageMap() },
    },
  )
}

function appendMsg(text: string) {
  const arr = messageMap.value[activePhone.value]
  if (!arr) return
  const last = arr[arr.length - 1]
  if (last && last.role === 'assistant') last.content += text
}

// 搜索联系人
watch(searchPhone, (val) => {
  if (val && val.length === 11 && /^1\d{10}$/.test(val)) {
    addContact(val)
    switchContact(val)
    searchPhone.value = ''
  }
})

// 初始化
if (store.isLoggedIn && store.userPhone) {
  activePhone.value = store.userPhone
  addContact(store.userPhone)
  loadOrders()
}
</script>

<style scoped>
.layout { display: flex; height: 100vh; background: #f5f6fa; }

/* ====== 左栏 ====== */
.left-panel {
  width: 240px; flex-shrink: 0; background: #fff; border-right: 1px solid #e8e8e8;
  display: flex; flex-direction: column;
}
.left-panel .panel-header { padding: 12px; }
.contact-list { flex: 1; overflow-y: auto; }
.contact-item {
  display: flex; align-items: center; gap: 10px; padding: 12px; cursor: pointer;
  border-bottom: 1px solid #f5f5f5; transition: background 0.15s;
}
.contact-item:hover, .contact-item.active { background: #f0f5ff; }
.contact-avatar {
  width: 36px; height: 36px; border-radius: 50%; background: #409eff; color: #fff;
  display: flex; align-items: center; justify-content: center; font-size: 13px; flex-shrink: 0;
}
.contact-info { flex: 1; min-width: 0; }
.contact-name { font-size: 14px; font-weight: 500; color: #303133; }
.contact-msg { font-size: 12px; color: #909399; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.contact-time { font-size: 11px; color: #c0c4cc; flex-shrink: 0; }

/* ====== 中栏 ====== */
.center-panel { flex: 1; display: flex; flex-direction: column; background: #fff; border-right: 1px solid #e8e8e8; }
.chat-header {
  display: flex; align-items: center; gap: 8px; padding: 12px 16px;
  background: #fff; border-bottom: 1px solid #f0f0f0; flex-shrink: 0;
}
.header-logo { font-weight: 700; font-size: 16px; color: #e60012; }
.header-sub { font-size: 13px; color: #666; }
.header-tag { margin-left: auto; }
.header-status { font-size: 12px; color: #67c23a; }
.chat-placeholder { padding: 60px 20px; text-align: center; color: #909399; font-size: 14px; }
.chat-body { flex: 1; overflow-y: auto; padding: 16px; background: #f5f6fa; }
.quick-row { display: flex; gap: 8px; margin-bottom: 16px; flex-wrap: wrap; }
.tool-status {
  display: flex; align-items: center; gap: 8px; padding: 8px 12px;
  background: #ecf5ff; border-radius: 8px; color: #409eff; font-size: 13px;
}
.chat-input { padding: 12px 16px; border-top: 1px solid #f0f0f0; flex-shrink: 0; background: #fff; }
.input-row { display: flex; gap: 8px; align-items: flex-end; }
.input-field { flex: 1; }
.send-btn { flex-shrink: 0; }

/* ====== 右栏 ====== */
.right-panel {
  width: 300px; flex-shrink: 0; background: #fff; display: flex; flex-direction: column;
}
.right-panel .panel-header { padding: 12px 16px; font-weight: 600; border-bottom: 1px solid #f0f0f0; }
.order-list { flex: 1; overflow-y: auto; padding: 8px; }
.order-card {
  padding: 12px; margin-bottom: 8px; border: 1px solid #f0f0f0; border-radius: 8px;
  cursor: pointer; transition: border-color 0.15s;
}
.order-card:hover { border-color: #409eff; }
.order-top { display: flex; justify-content: space-between; margin-bottom: 4px; }
.order-id { font-weight: 600; color: #303133; }
.order-status { font-size: 12px; padding: 1px 6px; border-radius: 4px; }
.s-shipped { background: #e6f7ff; color: #1890ff; }
.s-done { background: #f6ffed; color: #52c41a; }
.s-pay { background: #fff7e6; color: #fa8c16; }
.s-cancel { background: #fff1f0; color: #ff4d4f; }
.s-paid { background: #f6ffed; color: #52c41a; }
.order-amount { font-size: 18px; font-weight: 700; color: #e60012; margin: 4px 0; }
.order-time { font-size: 12px; color: #999; margin-bottom: 6px; }
.order-items { display: flex; flex-wrap: wrap; gap: 4px; margin-bottom: 8px; }
.order-item-tag { font-size: 11px; padding: 2px 6px; background: #f5f5f5; border-radius: 3px; }
.order-more { font-size: 11px; color: #409eff; }
.order-actions { display: flex; gap: 6px; }
</style>
