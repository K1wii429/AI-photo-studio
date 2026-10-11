<script setup>
import { useRouter } from 'vue-router'
import { session, clearSession } from './api'
const router = useRouter()
function logout() {
  clearSession()
  router.push('/')
}
</script>

<template>
  <el-container style="min-height: 100vh">
    <el-header class="site-header">
      <h2 class="brand">📷 AI 照相馆</h2>
      <el-menu class="site-nav" mode="horizontal" :default-active="$route.path" router :ellipsis="false">
        <el-menu-item index="/">工作台</el-menu-item>
        <el-menu-item index="/works">我的作品</el-menu-item>
      </el-menu>
      <span v-if="session.loggedIn" class="account-name">你好，{{ session.username }}</span>
      <el-button v-if="session.loggedIn" class="logout-button" size="small" @click="logout">退出</el-button>
    </el-header>
    <el-main>
      <router-view />
    </el-main>
    <el-footer style="text-align: center; color: #999; font-size: 12px">
      AI 照相馆 · 照片处理工作台 · 双引擎：千问 API + 本地扩散模型
    </el-footer>
  </el-container>
</template>
<style scoped>
.site-header { display: flex; align-items: center; gap: 12px; border-bottom: 1px solid #eee; }
.brand { margin: 0 28px 0 0; white-space: nowrap; }
.site-nav { flex: 1; min-width: 0; }
.account-name { white-space: nowrap; }
@media (max-width: 600px) {
  .site-header { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 4px 8px; height: auto; padding: 8px 12px; }
  .brand { grid-column: 1; font-size: 18px; margin: 0; }
  .logout-button { grid-column: 2; grid-row: 1; }
  .account-name { grid-column: 1 / -1; overflow: hidden; text-overflow: ellipsis; font-size: 12px; }
  .site-nav { grid-column: 1 / -1; width: 100%; min-width: 0; }
}
</style>
