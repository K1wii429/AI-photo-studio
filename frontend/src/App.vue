<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import api, { saveToken } from './api'

const router = useRouter()
const loggedIn = ref(!!localStorage.getItem('token'))
const username = ref(localStorage.getItem('username') || '')

function logout() {
  localStorage.removeItem('token')
  localStorage.removeItem('username')
  loggedIn.value = false
  username.value = ''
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
      <span v-if="loggedIn" style="margin-right: 12px">你好，{{ username }}</span>
      <el-button v-if="loggedIn" size="small" @click="logout">退出</el-button>
    </el-header>
    <el-main>
      <router-view @login-success="loggedIn = true; username = $event" />
    </el-main>
    <el-footer style="text-align: center; color: #999; font-size: 12px">
      AI 照相馆 · 课程项目骨架 · 双引擎：千问 API + 本地扩散模型
    </el-footer>
  </el-container>
</template>
