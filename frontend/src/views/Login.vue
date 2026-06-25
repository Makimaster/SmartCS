<template>
  <div class="login-page">
    <div class="login-card">
      <div class="login-logo">🛒</div>
      <h2>SmartCS 智能客服</h2>
      <p class="sub">请输入手机号开始咨询</p>

      <el-input
        v-model="phone"
        placeholder="请输入11位手机号"
        size="large"
        maxlength="11"
        class="phone-input"
        @keydown.enter="doLogin"
      >
        <template #prefix>📱</template>
      </el-input>

      <el-button
        type="primary"
        size="large"
        :disabled="!validPhone"
        :loading="loading"
        class="login-btn"
        @click="doLogin"
      >
        进入客服
      </el-button>

      <div class="tips">
        <p>测试手机号：13884093639（33单）</p>
        <p>或任意11位手机号体验完整功能</p>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { useRouter } from 'vue-router'
import { useChatStore } from '@/stores/chat'

const router = useRouter()
const store = useChatStore()
const phone = ref('')
const loading = ref(false)

const validPhone = computed(() => /^1\d{10}$/.test(phone.value))

function doLogin() {
  if (!validPhone.value) return
  loading.value = true
  store.setPhone(phone.value)
  setTimeout(() => {
    router.push('/chat')
  }, 300)
}
</script>

<style scoped>
.login-page {
  height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
}
.login-card {
  width: 380px;
  padding: 40px;
  background: #fff;
  border-radius: 16px;
  text-align: center;
  box-shadow: 0 20px 60px rgba(0,0,0,0.15);
}
.login-logo { font-size: 56px; margin-bottom: 8px; }
h2 { font-size: 22px; color: #303133; margin: 0 0 4px; }
.sub { font-size: 14px; color: #909399; margin-bottom: 24px; }
.phone-input { margin-bottom: 16px; }
.login-btn { width: 100%; }
.tips {
  margin-top: 20px; padding-top: 16px; border-top: 1px solid #f0f0f0;
  font-size: 12px; color: #c0c4cc; line-height: 1.8;
}
</style>
