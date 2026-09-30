<script setup>
import { ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import api, { session, saveToken, errorMessage } from '../api'

const mode = ref('login')
const credentials = ref({ username: '', password: '' })
const profile = ref({ display_name: '', email: '' })
const busy = ref(false)
let revision = 0
watch(() => session.loggedIn, async (loggedIn) => {
  const current = ++revision
  profile.value = { display_name: '', email: '' }
  if (!loggedIn) return
  try {
    const { data } = await api.get('/users/me')
    if (current === revision) profile.value = { display_name: data.display_name, email: data.email }
  } catch (error) { ElMessage.error(errorMessage(error)) }
}, { immediate: true })

async function authenticate() {
  if (busy.value) return
  const { username, password } = credentials.value
  if (username.length < 3 || password.length < 6) return ElMessage.warning('用户名至少3字，密码至少6字')
  busy.value = true
  try {
    if (mode.value === 'register') await api.post('/auth/register', credentials.value)
    const { data } = await api.post('/auth/login', new URLSearchParams(credentials.value))
    saveToken(data.access_token, username)
    credentials.value.password = ''
    ElMessage.success(mode.value === 'register' ? '注册并登录成功' : '登录成功')
  } catch (error) { ElMessage.error(errorMessage(error)) }
  finally { busy.value = false }
}
async function saveProfile() {
  busy.value = true
  try {
    await api.put('/users/me', profile.value)
    ElMessage.success('个人资料已保存')
  } catch (error) { ElMessage.error(errorMessage(error)) }
  finally { busy.value = false }
}
</script>
<template>
  <el-card :header="session.loggedIn ? '个人资料' : '登录与注册'">
    <el-form v-if="!session.loggedIn" label-position="top" @submit.prevent="authenticate">
      <el-radio-group v-model="mode" :disabled="busy"><el-radio-button value="login">登录</el-radio-button><el-radio-button value="register">注册</el-radio-button></el-radio-group>
      <el-form-item label="用户名"><el-input v-model="credentials.username" :maxlength="50" autocomplete="username" :disabled="busy" /></el-form-item>
      <el-form-item label="密码"><el-input v-model="credentials.password" type="password" show-password :maxlength="64" :autocomplete="mode === 'register' ? 'new-password' : 'current-password'" :disabled="busy" /></el-form-item>
      <el-button type="primary" native-type="submit" :loading="busy">{{ mode === 'register' ? '注册并登录' : '登录' }}</el-button>
    </el-form>
    <el-form v-else label-position="top" @submit.prevent="saveProfile">
      <p>账号：{{ session.username }}</p>
      <el-form-item label="昵称"><el-input v-model="profile.display_name" :maxlength="50" :disabled="busy" /></el-form-item>
      <el-form-item label="邮箱"><el-input v-model="profile.email" type="email" :maxlength="120" :disabled="busy" /></el-form-item>
      <el-button native-type="submit" :loading="busy">保存资料</el-button>
    </el-form>
  </el-card>
</template>
