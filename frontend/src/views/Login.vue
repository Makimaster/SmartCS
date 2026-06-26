<template>
  <div class="login-page">
    <!-- 枫叶装饰 -->
    <div class="leaf leaf-1"></div>
    <div class="leaf leaf-2"></div>
    <div class="leaf leaf-3"></div>
    <div class="leaf leaf-4"></div>
    <div class="leaf leaf-5"></div>
    <div class="leaf leaf-6"></div>
    <div class="leaf leaf-7"></div>
    <div class="leaf leaf-8"></div>

    <!-- 返回首页 -->
    <router-link class="back-home" to="/">← 返回首页</router-link>

    <!-- 登录卡片 -->
    <div class="login-card">
      <div class="login-logo">SMARTCS</div>
      <h2>智能客服</h2>
      <p class="sub">让每一次客户咨询，都变成成交机会</p>

      <el-input
        v-model="phone"
        placeholder="请输入11位手机号"
        size="large"
        maxlength="11"
        class="phone-input"
        @keydown.enter="doLogin"
      />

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
  position: relative;
  height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #faece7;
  overflow: hidden;
  font-family:
    'Sarasa Gothic SC',
    'Source Han Sans SC',
    'PingFang SC',
    'Microsoft YaHei',
    -apple-system,
    sans-serif;
}

/* ---- 落页装饰 ---- */
.leaf {
  position: absolute;
  width: 48px;
  height: 48px;
  background: #d85a30;
  border-radius: 0 50% 50% 50%;
  opacity: 0.12;
  pointer-events: none;
}

.leaf-1 { top: 6%; left: 8%; transform: rotate(30deg) scale(1.1); }
.leaf-2 { top: 12%; right: 10%; transform: rotate(-40deg) scale(0.8); }
.leaf-3 { top: 35%; left: 4%; transform: rotate(70deg) scale(0.6); }
.leaf-4 { top: 55%; right: 6%; transform: rotate(-20deg) scale(1.0); }
.leaf-5 { bottom: 18%; left: 10%; transform: rotate(110deg) scale(0.7); }
.leaf-6 { bottom: 10%; right: 14%; transform: rotate(-60deg) scale(0.9); }
.leaf-7 { top: 25%; left: 60%; transform: rotate(55deg) scale(0.5); }
.leaf-8 { bottom: 30%; right: 25%; transform: rotate(-80deg) scale(0.55); }

/* ---- 返回首页 ---- */
.back-home {
  position: absolute;
  top: 28px;
  left: 40px;
  font-size: 14px;
  color: #993c1d;
  text-decoration: none;
  cursor: pointer;
  z-index: 1;
}
.back-home:hover {
  color: #d85a30;
}

/* ---- 登录卡片 ---- */
.login-card {
  position: relative;
  z-index: 1;
  width: 400px;
  padding: 48px 40px;
  background: #ffffff;
  border-radius: 16px;
  text-align: center;
  box-shadow: 0 8px 40px rgba(74, 27, 12, 0.08);
}

.login-logo {
  font-size: 28px;
  font-weight: 800;
  color: #993c1d;
  letter-spacing: 3px;
  margin-bottom: 8px;
}

h2 {
  font-size: 20px;
  font-weight: 600;
  color: #4a1b0c;
  margin: 0 0 8px;
}

.sub {
  font-size: 13px;
  color: #b4b2a9;
  margin-bottom: 28px;
  line-height: 1.5;
}

/* ---- Element Plus 输入框覆盖 ---- */
.phone-input {
  margin-bottom: 20px;
}
.phone-input :deep(.el-input__wrapper) {
  background: #faf9f6;
  border-radius: 8px;
  box-shadow: 0 0 0 1px #e5e0da inset;
  padding: 0 16px;
}
.phone-input :deep(.el-input__wrapper:hover) {
  box-shadow: 0 0 0 1px #d85a30 inset;
}
.phone-input :deep(.el-input__wrapper.is-focus) {
  box-shadow: 0 0 0 1px #d85a30 inset;
  background: #ffffff;
}
.phone-input :deep(.el-input__inner) {
  color: #4a1b0c;
  font-size: 15px;
}
.phone-input :deep(.el-input__inner::placeholder) {
  color: #c4c0b8;
}

/* ---- Element Plus 按钮覆盖 ---- */
.login-btn {
  width: 100%;
  height: 48px;
  font-size: 16px;
  font-weight: 700;
  border-radius: 8px;
  border: none;
  --el-button-bg-color: #d85a30;
  --el-button-border-color: #d85a30;
  --el-button-hover-bg-color: #c44d28;
  --el-button-hover-border-color: #c44d28;
  --el-button-active-bg-color: #b04420;
  --el-button-active-border-color: #b04420;
  --el-button-disabled-bg-color: #f5c4b3;
  --el-button-disabled-border-color: #f5c4b3;
}
.login-btn :deep(span) {
  color: #ffffff;
}

/* ---- 底部提示 ---- */
.tips {
  margin-top: 24px;
  padding-top: 16px;
  border-top: 1px solid #f0ede8;
  font-size: 12px;
  color: #b4b2a9;
  line-height: 1.8;
}
.tips p {
  margin: 0;
}
</style>