<script setup>
import { onBeforeUnmount, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import api, { errorMessage } from '../api'
import PrivateImage from '../components/PrivateImage.vue'
import { generationMode } from '../lib/generationMode'

const route = useRoute()
const router = useRouter()
const task = ref(null)
const saving = ref(false)
const selected = ref(0)
const retrying = ref(false)
const loadError = ref('')
const labels = { pending: '排队中', running: '生成中', done: '已完成', failed: '失败' }
let timer
let revision = 0
async function poll(current) {
  try {
    const { data } = await api.get(`/tasks/${route.params.id}`)
    if (current !== revision) return
    task.value = data
    loadError.value = ''
    if (!['done', 'failed'].includes(data.status)) timer = setTimeout(() => poll(current), 2000)
  } catch (error) {
    if (current === revision) loadError.value = errorMessage(error, '任务查询失败，请重新加载')
  }
}
function reload() {
  clearTimeout(timer)
  poll(++revision)
}
async function retry() {
  retrying.value = true
  try {
    const { data } = await api.post(`/tasks/${task.value.id}/retry`)
    router.replace(`/tasks/${data.id}`)
  } catch (error) { ElMessage.error(errorMessage(error)) }
  finally { retrying.value = false }
}
async function saveWork(edit = false) {
  saving.value = true
  try {
    const { data } = await api.post('/works', { task_id: task.value.id, title: `作品 #${task.value.id}`, result_index: selected.value })
    ElMessage.success('已保存到作品相册')
    router.push(edit ? `/works/${data.id}` : '/works')
  } catch (error) { ElMessage.error(errorMessage(error)) }
  finally { saving.value = false }
}
watch(() => route.params.id, () => { task.value = null; selected.value = 0; reload() }, { immediate: true })
onBeforeUnmount(() => { revision++; clearTimeout(timer) })
</script>
<template>
  <el-alert v-if="loadError" :title="loadError" type="error" :closable="false" />
  <el-button v-if="loadError" @click="reload">重新加载</el-button>
  <el-card v-if="task" :header="`生成任务 #${task.id}`">
    <p>路线：{{ generationMode(task.params?.category, task.route).label }}</p>
    <el-alert v-if="task.mock" title="模拟生成：当前结果为原图副本，用于验证交互流程，不代表 AI 编辑效果。" type="warning" :closable="false" />
    <el-progress :percentage="task.progress" :status="task.status === 'failed' ? 'exception' : task.status === 'done' ? 'success' : undefined" />
    <p>状态：{{ labels[task.status] || task.status }}</p>
    <el-alert v-if="task.error" type="error" :title="task.error" :closable="false" />
    <el-radio-group v-model="selected" v-if="task.results?.length" style="display: flex; flex-wrap: wrap; gap: 16px">
      <div v-for="(r, index) in task.results" :key="r" style="width: min(100%, 320px)"><PrivateImage :src="r" fit="contain" style="width: 100%; height: 300px" /><el-radio :value="index">方案 {{ index + 1 }}</el-radio></div>
    </el-radio-group>
    <p><el-button v-if="task.status === 'done'" type="primary" :loading="saving" @click="saveWork(false)">保存选中方案</el-button><el-button v-if="task.status === 'done'" :loading="saving" @click="saveWork(true)">保存并编辑</el-button><el-button v-if="task.status === 'failed'" type="primary" :loading="retrying" @click="retry">重试任务</el-button><el-button @click="router.push('/')">返回工作台</el-button></p>
  </el-card>
  <el-empty v-else-if="!loadError" description="正在加载任务…" />
</template>
