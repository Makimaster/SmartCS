<template>
  <div class="product-card">
    <img :src="product.image_url || ''" class="cover" alt="" />
    <div class="info">
      <div class="name">{{ product.name }}</div>
      <div class="price">¥{{ product.price }}</div>
      <div class="tags">
        <el-tag v-for="t in product.tags || []" :key="t" size="small">{{ t }}</el-tag>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
interface Product {
  name: string
  price: number
  image_url?: string
  tags?: string[]
}
defineProps<{ product: Product }>()
</script>

<style scoped>
.product-card {
  display: flex;
  gap: 12px;
  padding: 10px;
  border: 1px solid #ebeef5;
  border-radius: 8px;
  background: #fff;
}
.cover {
  width: 64px;
  height: 64px;
  object-fit: cover;
  border-radius: 6px;
  background: #f0f0f0;
}
.price {
  color: #f56c6c;
  font-weight: 600;
}
</style>
