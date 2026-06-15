import { defineStore } from 'pinia'
import { ref } from 'vue'

export const useKnowledgeStore = defineStore('knowledge', () => {
  const stats = ref<Record<string, unknown>>({})
  // TODO(模块6): 知识库列表、检索测试结果等状态
  return { stats }
})
