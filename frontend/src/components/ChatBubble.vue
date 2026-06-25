<template>
  <div :class="['bubble-row', role]">
    <div class="bubble">
      <!-- eslint-disable-next-line vue/no-v-html -->
      <div v-html="rendered"></div>
      <div v-if="products?.length" class="product-cards">
        <div v-for="p in products" :key="p.id" class="product-card">
          <div class="product-img-placeholder">{{ p.name[0] }}</div>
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
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { marked } from 'marked'
import type { Product } from '@/stores/chat'

const props = defineProps<{ role: 'user' | 'assistant'; content: string; products?: Product[] }>()

const rendered = computed(() =>
  props.role === 'assistant' ? marked.parse(props.content || '') : escapeHtml(props.content),
)

function escapeHtml(s: string) {
  return s.replace(/[&<>]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' })[c] as string)
}
</script>

<style scoped>
.bubble-row {
  display: flex;
  margin-bottom: 12px;
}
.bubble-row.user {
  justify-content: flex-end;
}
.bubble {
  max-width: 75%;
  padding: 10px 14px;
  border-radius: 10px;
  line-height: 1.5;
  word-break: break-word;
}
.user .bubble {
  background: #409eff;
  color: #fff;
}
.assistant .bubble {
  background: #fff;
  border: 1px solid #ebeef5;
}
.product-cards {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 12px;
}
.product-card {
  display: flex;
  gap: 10px;
  padding: 8px;
  background: #f7f8fa;
  border-radius: 6px;
}
.product-img-placeholder {
  width: 60px;
  height: 60px;
  border-radius: 6px;
  background: linear-gradient(135deg, #409eff, #67c23a);
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 22px;
  font-weight: 600;
  flex-shrink: 0;
}
.product-info {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.product-name {
  font-size: 14px;
  font-weight: 500;
  color: #303133;
}
.product-price {
  font-size: 14px;
  font-weight: 600;
  color: #e6a23c;
}
.product-tags {
  display: flex;
  gap: 4px;
  flex-wrap: wrap;
}
.tag {
  font-size: 12px;
  padding: 1px 6px;
  background: #ecf5ff;
  color: #409eff;
  border-radius: 4px;
}
.user .product-card {
  background: rgba(255, 255, 255, 0.15);
}
.user .product-name {
  color: #fff;
}
.user .tag {
  background: rgba(255, 255, 255, 0.2);
  color: #fff;
}
</style>
