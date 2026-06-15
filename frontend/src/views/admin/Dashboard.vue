<template>
  <div>
    <h3>数据看板</h3>
    <div class="cards">
      <StatCard title="今日对话量" :value="0" />
      <StatCard title="自动解决率" value="0%" />
      <StatCard title="平均响应" value="0ms" />
      <StatCard title="用户满意度" value="0" />
    </div>
    <!-- TODO(模块6): ECharts 趋势图 / 意图分布饼图 / 热点问题柱状图 / 情感趋势 -->
    <el-empty description="待开发：趋势图、意图分布、热点问题（ECharts）" />
  </div>
</template>

<script setup lang="ts">
import StatCard from '@/components/StatCard.vue'
</script>

<style scoped>
.cards {
  display: flex;
  gap: 16px;
  margin-bottom: 24px;
}
</style>
