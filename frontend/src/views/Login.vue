<template>
  <div class="login">
    <h2>SmartCS 管理后台登录</h2>
    <!-- TODO(模块6): 登录表单与鉴权 -->
    <el-button type="primary" @click="$router.push('/admin/dashboard')">进入后台</el-button>
  </div>
</template>

<script setup lang="ts"></script>

<style scoped>
.login {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 100vh;
  gap: 16px;
}
</style>
