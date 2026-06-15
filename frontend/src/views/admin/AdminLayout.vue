<template>
  <el-container class="admin">
    <el-aside width="200px">
      <div class="logo">SmartCS 后台</div>
      <el-menu :default-active="$route.name?.toString()" router>
        <el-menu-item index="dashboard" :route="{ name: 'dashboard' }">数据看板</el-menu-item>
        <el-menu-item index="knowledge" :route="{ name: 'knowledge' }">知识库管理</el-menu-item>
        <el-menu-item index="tickets" :route="{ name: 'tickets' }">工单管理</el-menu-item>
        <el-menu-item index="settings" :route="{ name: 'settings' }">系统配置</el-menu-item>
      </el-menu>
    </el-aside>
    <el-main>
      <router-view />
    </el-main>
  </el-container>
</template>

<script setup lang="ts"></script>

<style scoped>
.admin {
  height: 100vh;
}
.logo {
  padding: 16px;
  font-weight: 600;
  color: #409eff;
}
</style>
