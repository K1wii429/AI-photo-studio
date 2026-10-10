<script setup>
import { reactive, ref, watch, onBeforeUnmount } from 'vue'
import { ElMessage } from 'element-plus'
import api, { errorMessage } from '../api'
import PrivateImage from './PrivateImage.vue'
import { createHistory } from '../lib/editHistory'
const props = defineProps({ work: { type: Object, required: true } })
const emit = defineEmits(['saved'])
const params = reactive({ brightness: 1, contrast: 1, beauty: 0 })
const zoom = ref(1)
const compare = ref(true)
const saving = ref(false)
const rendering = ref(false)
const preview = ref('')
const historyState = ref({ undo: false, redo: false })
let history, timer, revision = 0
function release() { if (preview.value) URL.revokeObjectURL(preview.value); preview.value = '' }
function syncHistory() { historyState.value = { undo: history.canUndo, redo: history.canRedo } }
function apply() { history.apply({ ...params }); syncHistory() }
function undo() { Object.assign(params, history.undo()); syncHistory() }
function redo() { Object.assign(params, history.redo()); syncHistory() }
watch(() => props.work.id, () => {
  release()
  Object.assign(params, { brightness: 1, contrast: 1, beauty: 0 }, props.work.edit_params)
  history = createHistory({ ...params }); syncHistory()
}, { immediate: true })
watch(() => [props.work.id, ...Object.values(params)], () => {
  clearTimeout(timer)
  const current = ++revision
  timer = setTimeout(async () => {
    rendering.value = true
    try {
      const { data } = await api.post(`/works/${props.work.id}/preview`, { ...params }, { responseType: 'blob' })
      if (current !== revision) return
      release(); preview.value = URL.createObjectURL(data)
    } catch (error) { if (current === revision) ElMessage.error(errorMessage(error)) }
    finally { if (current === revision) rendering.value = false }
  }, 160)
}, { immediate: true })
async function save() {
  saving.value = true
  try {
    apply()
    const { data } = await api.post(`/works/${props.work.id}/edit`, { ...params })
    emit('saved', data)
  } catch (error) { ElMessage.error(errorMessage(error)) }
  finally { saving.value = false }
}
onBeforeUnmount(() => { revision++; clearTimeout(timer); release() })
</script>
<template>
  <el-form label-position="top">
    <el-form-item label="亮度"><el-slider v-model="params.brightness" :min="0.5" :max="1.5" :step="0.01" @change="apply" /></el-form-item>
    <el-form-item label="对比度"><el-slider v-model="params.contrast" :min="0.5" :max="1.5" :step="0.01" @change="apply" /></el-form-item>
    <el-form-item label="美颜强度"><el-slider v-model="params.beauty" :min="0" :max="1" :step="0.01" @change="apply" /></el-form-item>
  </el-form>
  <p><el-button :disabled="!historyState.undo" @click="undo">撤销</el-button><el-button :disabled="!historyState.redo" @click="redo">重做</el-button><el-button @click="Object.assign(params, { brightness: 1, contrast: 1, beauty: 0 }); apply()">恢复原图</el-button><el-checkbox v-model="compare">前后对比</el-checkbox></p>
  <p>缩放 <el-input-number v-model="zoom" :min="0.5" :max="3" :step="0.25" /> <span v-if="rendering">预览更新中…</span></p>
  <div class="comparison" :class="{ single: !compare }">
    <figure v-if="compare"><figcaption>调整前</figcaption><div class="viewport"><PrivateImage :src="work.source_path || work.image_path" fit="contain" :style="{ transform: `scale(${zoom})` }" /></div></figure>
    <figure><figcaption>当前效果</figcaption><div class="viewport"><PrivateImage :src="preview || work.image_path" fit="contain" :style="{ transform: `scale(${zoom})` }" /></div></figure>
  </div>
  <el-button type="primary" :loading="saving" @click="save">保存为新版本</el-button>
</template>
<style scoped>
.comparison { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 20px; }
.single { grid-template-columns: 1fr; }
figure { margin: 0; min-width: 0; }
figcaption { margin-bottom: 8px; text-align: center; }
.viewport { overflow: auto; height: 360px; background: #f3f4f6; display: grid; place-items: center; }
.viewport .el-image { width: 100%; height: 320px; transform-origin: center; }
@media(max-width: 640px) { .comparison { grid-template-columns: 1fr; } }
</style>
