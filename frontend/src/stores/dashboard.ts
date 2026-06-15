import { defineStore } from 'pinia'
import { ref } from 'vue'

export const useDashboardStore = defineStore('dashboard', () => {
  const overview = ref<Record<string, unknown>>({})
  // TODO(模块6): 趋势、意图分布、热点问题等看板数据
  return { overview }
})
