<template>
  <div :class="['bubble-row', role]">
    <!-- eslint-disable-next-line vue/no-v-html -->
    <div class="bubble" v-html="rendered"></div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { marked } from 'marked'

const props = defineProps<{ role: 'user' | 'assistant'; content: string }>()

// Agent 回复支持 Markdown 渲染；用户消息按纯文本处理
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
</style>
