<template>
  <div class="stat-card">
    <div class="title">{{ title }}</div>
    <div class="value">{{ value }}</div>
  </div>
</template>

<script setup lang="ts">
defineProps<{ title: string; value: string | number }>()
</script>

<style scoped>
.stat-card {
  flex: 1;
  padding: 20px;
  border-radius: 8px;
  background: #fff;
  border: 1px solid #ebeef5;
}
.title {
  color: #909399;
  font-size: 14px;
}
.value {
  font-size: 28px;
  font-weight: 600;
  margin-top: 8px;
}
</style>
