<template>
  <div :class="['bubble-row', role]">
    <!-- AI 头像 -->
    <div v-if="role === 'assistant'" class="avatar">
      <img src="@/assets/7140ab402de7c8.png" alt="AI" />
    </div>
    <div class="bubble">
      <!-- eslint-disable-next-line vue/no-v-html -->
      <div v-html="rendered"></div>
      <div v-if="products?.length" class="product-section">
        <div class="section-title">推荐商品</div>
        <div class="product-cards">
          <div v-for="p in products" :key="p.id" class="product-card" @click="recordClick(p)">
            <div class="product-thumb">{{ p.name[0] }}</div>
            <div class="product-info">
              <div class="product-name">{{ p.name }}</div>
              <div class="product-price">¥{{ p.price.toFixed(2) }}</div>
              <div class="product-tags">
                <span v-for="tag in p.tags" :key="tag" class="tag">{{ tag }}</span>
              </div>
            </div>
          </div>
        </div>
      </div>
      <div v-if="alternatives?.length" class="product-section alternative-section">
        <div class="section-title">可参考替代方向</div>
        <div class="product-cards">
          <div v-for="p in alternatives" :key="p.id" class="product-card alternative-card" @click="recordClick(p)">
            <div class="product-thumb alternative-img">{{ p.name[0] }}</div>
            <div class="product-info">
              <div class="product-name">{{ p.name }}</div>
              <div class="product-price">¥{{ p.price.toFixed(2) }}</div>
              <div class="product-tags">
                <span v-for="tag in p.tags" :key="tag" class="tag alternative-tag">{{ tag }}</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
    <!-- 用户头像 -->
    <div v-if="role === 'user'" class="avatar user-avatar">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
        <circle cx="12" cy="8" r="4"/><path d="M4 20c0-4 4-7 8-7s8 3 8 7"/>
      </svg>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, watch } from 'vue'
import { marked } from 'marked'
import type { Product } from '@/stores/chat'
import { useChatStore } from '@/stores/chat'
import { recommendApi } from '@/api/recommend'

const props = defineProps<{
  role: 'user' | 'assistant'
  content: string
  products?: Product[]
  alternatives?: Product[]
}>()

const store = useChatStore()
const exposedKeys = new Set<string>()

const rendered = computed(() =>
  props.role === 'assistant' ? marked.parse(props.content || '') : escapeHtml(props.content),
)

watch(
  () => [props.products, props.alternatives],
  () => {
    for (const product of [...(props.products || []), ...(props.alternatives || [])]) {
      const key = `${product.requestId || ''}:${product.id}:exposure`
      if (!product.requestId || exposedKeys.has(key)) continue
      exposedKeys.add(key)
      void recordEvent(product, 'exposure')
    }
  },
  { deep: true, immediate: true },
)

function escapeHtml(s: string) {
  return s.replace(/[&<>]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' })[c] as string)
}

function recordClick(product: Product) {
  void recordEvent(product, 'click')
}

async function recordEvent(product: Product, eventType: 'exposure' | 'click') {
  const productId = Number(product.id)
  if (!product.requestId || !Number.isFinite(productId)) return
  try {
    await recommendApi.recordEvent({
      event_type: eventType,
      request_id: product.requestId,
      product_id: productId,
      strategy: product.strategy || 'semantic',
      position: product.position || 1,
      session_id: store.sessionId,
      user_id: store.userPhone || undefined,
    })
  } catch {
    // 推荐反馈不能影响主聊天链路。
  }
}
</script>

<style scoped>
.bubble-row {
  display: flex;
  align-items: flex-start;
  margin-bottom: 16px;
  gap: 10px;
}
.bubble-row.user {
  flex-direction: row-reverse;
}
.bubble {
  max-width: 72%;
  padding: 10px 14px;
  border-radius: 10px;
  line-height: 1.6;
  word-break: break-word;
  font-size: 14px;
}

/* ---- 头像 ---- */
.avatar {
  width: 34px;
  height: 34px;
  border-radius: 50%;
  background: #4a1b0c;
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  overflow: hidden;
}
.avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.user-avatar {
  background: #d85a30;
}

/* ---- 用户气泡 ---- */
.user .bubble {
  background: #d85a30;
  color: #fff;
  border-radius: 10px 4px 10px 10px;
}

/* ---- AI 气泡 ---- */
.assistant .bubble {
  background: #fff;
  border: 1px solid #e5e0da;
  border-radius: 4px 10px 10px 10px;
  color: #4a1b0c;
}
.product-section {
  margin-top: 12px;
}
.section-title {
  margin-bottom: 6px;
  font-size: 12px;
  font-weight: 600;
  color: #606266;
}
.product-cards {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.product-card {
  display: flex;
  gap: 10px;
  padding: 10px;
  background: #faf8f5;
  border-radius: 10px;
  border: 1px solid #f0ede8;
  box-shadow: 0 2px 8px rgba(74, 27, 12, 0.04);
  cursor: pointer;
}
.product-thumb {
  width: 56px;
  height: 56px;
  border-radius: 8px;
  background: #faece7;
  color: #993c1d;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 20px;
  font-weight: 700;
  flex-shrink: 0;
}
.alternative-card {
  border: 1px dashed #dcdfe6;
  background: #fbfbfc;
}
.alternative-img {
  background: #f4f4f5;
  color: #606266;
}
.product-info {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}
.product-name {
  font-size: 13px;
  font-weight: 500;
  color: #4a1b0c;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.product-price {
  font-size: 15px;
  font-weight: 700;
  color: #993c1d;
}
.product-tags {
  display: flex;
  gap: 4px;
  flex-wrap: wrap;
}
.tag {
  font-size: 11px;
  padding: 1px 6px;
  background: #faece7;
  color: #993c1d;
  border-radius: 4px;
}
.alternative-tag {
  background: #f4f4f5;
  color: #606266;
}
.user .product-card {
  background: rgba(255, 255, 255, 0.12);
  border-color: rgba(255, 255, 255, 0.15);
  box-shadow: none;
}
.user .product-thumb {
  background: rgba(255, 255, 255, 0.2);
  color: #fff;
}
.user .product-name {
  color: #fff;
}
.user .product-price {
  color: #fff;
}
.user .tag {
  background: rgba(255, 255, 255, 0.2);
  color: #fff;
}
</style>
