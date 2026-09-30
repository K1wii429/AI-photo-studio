<script setup>
// 任务页（F39）：轮询进度 → 展示结果 → 保存为作品（F26）
// 成员A：可在此加 F24 前后对比、F23 参数微调入口
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import api from '../api'

const route = useRoute()
const router = useRouter()
const task = ref(null)
const timer = ref(null)
const saving = ref(false)

async function poll() {
  try {
    const { data } = await api.get(`/tasks/${route.params.id}`)
    task.value = data
    if (data.status === 'done' || data.status === 'failed') clearInterval(timer.value)
  } catch (e) {
    ElMessage.error('任务查询失败')
    clearInterval(timer.value)
  }
}

async function saveWork() {
  saving.value = true
  try {
    await api.post('/works', { task_id: Number(route.params.id), title: `作品 #${route.params.id}` })
    ElMessage.success('已保存到作品相册')
    router.push('/works')
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '保存失败')
  } finally {
    saving.value = false
  }
}

onMounted(() => {
  poll()
  timer.value = setInterval(poll, 2000)
})
onBeforeUnmount(() => clearInterval(timer.value))
</script>

<template>
  <el-card v-if="task" header="生成任务">
    <p>路线：{{ task.route === 'cloud' ? '云端（千问 API）' : '本地（扩散模型）' }}</p>
    <el-progress :percentage="task.progress" :status="task.status === 'failed' ? 'exception' : undefined" />
    <p>
      状态：
      <el-tag :type="task.status === 'done' ? 'success' : task.status === 'failed' ? 'danger' : 'info'">
        {{ task.status }}
      </el-tag>
    </p>
    <el-alert v-if="task.error" type="error" :title="task.error" :closable="false" />
    <el-divider />
    <el-row :gutter="12" v-if="task.results?.length">
      <el-col v-for="r in task.results" :key="r" :span="8">
        <el-image :src="r" fit="contain" style="width: 100%; height: 300px" :preview-src-list="task.results" />
      </el-col>
    </el-row>
    <el-button
      v-if="task.status === 'done'"
      type="primary"
      style="margin-top: 16px"
      :loading="saving"
      @click="saveWork"
    >
      保存为作品
    </el-button>
  </el-card>
  <el-empty v-else description="加载中…" />
</template>
