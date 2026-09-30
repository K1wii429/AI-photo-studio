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
    <el-header style="display: flex; align-items: center; border-bottom: 1px solid #eee">
      <h2 style="margin: 0; margin-right: 40px">📷 AI 照相馆</h2>
      <el-menu mode="horizontal" :default-active="$route.path" router style="flex: 1" :ellipsis="false">
        <el-menu-item index="/">工作台</el-menu-item>
        <el-menu-item index="/works">我的作品</el-menu-item>
      </el-menu>
      <span v-if="session.loggedIn" style="margin-right: 12px">你好，{{ session.username }}</span>
      <el-button v-if="session.loggedIn" size="small" @click="logout">退出</el-button>
    </el-header>
    <el-main>
      <router-view />
    </el-main>
    <el-footer style="text-align: center; color: #999; font-size: 12px">
      AI 照相馆 · 照片处理工作台 · 双引擎：千问 API + 本地扩散模型
    </el-footer>
  </el-container>
</template>
