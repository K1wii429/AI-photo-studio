<script setup>
// 工作台：登录注册 → 上传照片（F04/F05）→ 提交生成任务（F39）
// 成员A：F03 摄像头拍摄、F06/F07 质检交互、F08/F22 模板选择在此页继续扩展
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import api, { saveToken } from '../api'

const router = useRouter()
const emit = defineEmits(['login-success'])

const loggedIn = ref(!!localStorage.getItem('token'))
const loginForm = ref({ username: '', password: '' })
const registerForm = ref({ username: '', password: '' })
const consent = ref(false)
const file = ref(null)
const route = ref('cloud')
const instruction = ref('')
const submitting = ref(false)

async function doLogin() {
  try {
    const body = new URLSearchParams(loginForm.value)
    const { data } = await api.post('/auth/login', body)
    saveToken(data.access_token, loginForm.value.username)
    loggedIn.value = true
    emit('login-success', loginForm.value.username)
    ElMessage.success('登录成功')
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '登录失败')
  }
}

async function doRegister() {
  try {
    await api.post('/auth/register', registerForm.value)
    ElMessage.success('注册成功，请登录')
    loginForm.value.username = registerForm.value.username
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '注册失败')
  }
}

function onFileChange(uploadFile) {
  file.value = uploadFile.raw
}

async function submitTask() {
  if (!file.value) return ElMessage.warning('请先选择照片')
  submitting.value = true
  try {
    const form = new FormData()
    form.append('file', file.value)
    form.append('consent', String(consent.value))
    const { data: photo } = await api.post('/photos/upload', form)
    const { data: task } = await api.post('/tasks', {
      photo_id: photo.id,
      route: route.value,
      params: { instruction: instruction.value || undefined },
    })
    router.push(`/tasks/${task.id}`)
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '提交失败')
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <el-row :gutter="20">
    <!-- 登录/注册（F01） -->
    <el-col :span="8" v-if="!loggedIn">
      <el-card header="登录">
        <el-form label-width="60px">
          <el-form-item label="用户名">
            <el-input v-model="loginForm.username" />
          </el-form-item>
          <el-form-item label="密码">
            <el-input v-model="loginForm.password" type="password" show-password />
          </el-form-item>
          <el-button type="primary" style="width: 100%" @click="doLogin">登录</el-button>
          <el-divider>没有账号？</el-divider>
          <el-form label-width="60px">
            <el-form-item label="用户名">
              <el-input v-model="registerForm.username" />
            </el-form-item>
            <el-form-item label="密码">
              <el-input v-model="registerForm.password" type="password" show-password />
            </el-form-item>
            <el-button style="width: 100%" @click="doRegister">注册（首个用户自动成为管理员）</el-button>
          </el-form>
        </el-form>
      </el-card>
    </el-col>

    <!-- 上传与任务提交（F04 / F39） -->
    <el-col :span="loggedIn ? 16 : 16">
      <el-card header="上传照片并生成">
        <el-upload
          drag
          :auto-upload="false"
          :limit="1"
          accept="image/jpeg,image/png,image/webp"
          :on-change="onFileChange"
          :disabled="!loggedIn"
        >
          <el-icon size="40"><upload-filled /></el-icon>
          <div>拖拽照片到这里，或点击选择（JPG/PNG/WebP，≤10MB）</div>
        </el-upload>
        <el-divider />
        <el-checkbox v-model="consent" :disabled="!loggedIn">
          我确认照片为本人或已获授权，并同意按隐私政策用于 AI 处理（合规要求）
        </el-checkbox>
        <el-form label-width="90px" style="margin-top: 12px">
          <el-form-item label="生成路线">
            <el-radio-group v-model="route" :disabled="!loggedIn">
              <el-radio value="cloud">云端（千问 API，快）</el-radio>
              <el-radio value="local">本地（扩散模型，免费离线）</el-radio>
            </el-radio-group>
          </el-form-item>
          <el-form-item label="编辑指令">
            <el-input
              v-model="instruction"
              placeholder="可选，如：把背景换成海边日落 / 换上黑色学士服"
              :disabled="!loggedIn"
            />
          </el-form-item>
          <el-button
            type="primary"
            style="width: 100%"
            :loading="submitting"
            :disabled="!loggedIn"
            @click="submitTask"
          >
            提交生成任务
          </el-button>
        </el-form>
      </el-card>
    </el-col>
  </el-row>
</template>
