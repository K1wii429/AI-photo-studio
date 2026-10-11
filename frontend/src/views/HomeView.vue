<script setup>
import { ref, watch, onBeforeUnmount, computed } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import api, { session, errorMessage } from '../api'
import AccountPanel from '../components/AccountPanel.vue'
import CameraCapture from '../components/CameraCapture.vue'
import PrivateImage from '../components/PrivateImage.vue'
import { generationMode } from '../lib/generationMode'

const router = useRouter()
const consent = ref(false)
const file = ref(null)
const preview = ref('')
const photo = ref(null)
const source = ref(null)
const quality = ref(null)
const route = ref('cloud')
const routeInfo = ref([])
const instruction = ref('')
const count = ref(1)
const background = ref('white')
const busy = ref(false)
const checkingFile = ref(false)
const spec = ref('one_inch')
const category = ref('')
const templates = ref([])
const templateId = ref(null)
const previewTemplate = ref(null)
let sessionRevision = 0
let fileRevision = 0
const locked = computed(() => busy.value || checkingFile.value || !session.loggedIn)
const visibleTemplates = computed(() => templates.value.filter((item) => !category.value || item.category === category.value))
const categories = computed(() => [...new Set(['idphoto', 'professional', 'portrait', 'avatar', 'graduation', ...templates.value.map((item) => item.category)])])
const categoryNames = { idphoto: '证件照', portrait: '写真', graduation: '毕业照', professional: '职业照', avatar: '头像', background: '背景' }
const selectedCategory = computed(() => category.value || templates.value.find((item) => item.id === templateId.value)?.category || '')
const currentMode = computed(() => generationMode(selectedCategory.value, route.value, routeInfo.value))
const selectedMock = computed(() => currentMode.value.mock)

function resetPhoto() {
  if (preview.value.startsWith('blob:')) URL.revokeObjectURL(preview.value)
  file.value = null
  photo.value = null
  source.value = null
  quality.value = null
  preview.value = ''
  fileRevision++
}
watch(() => session.loggedIn, async (loggedIn) => {
  const revision = ++sessionRevision
  resetPhoto()
  consent.value = false
  routeInfo.value = []
  if (!loggedIn) return
  try {
    const { data } = await api.get('/tasks/routes')
    if (revision === sessionRevision) {
      routeInfo.value = data.routes
      route.value = data.default
    }
  } catch (error) { ElMessage.error(errorMessage(error)) }
}, { immediate: true })
async function loadTemplates() {
  try { templates.value = (await api.get('/templates')).data }
  catch (error) { ElMessage.error(errorMessage(error, '模板加载失败，请刷新模板')) }
}
loadTemplates()
watch(category, () => { templateId.value = null })
async function selectFile(eventOrFile) {
  const candidate = eventOrFile instanceof File ? eventOrFile : eventOrFile.target.files?.[0]
  if (!candidate || locked.value) return
  if (!['image/jpeg', 'image/png', 'image/webp'].includes(candidate.type)) return ElMessage.warning('请选择 JPG、PNG 或 WebP 图片')
  if (candidate.size > 10 * 1024 * 1024) return ElMessage.warning('图片不能超过10MB')
  resetPhoto()
  const revision = fileRevision
  checkingFile.value = true
  try {
    const bitmap = await createImageBitmap(candidate)
    const { width, height } = bitmap
    bitmap.close()
    if (width < 128 || height < 128 || width * height > 24000000 || Math.max(width, height) > 10000) throw new Error('图片短边至少128像素，最多2400万像素，单边不超过10000像素')
    if (revision !== fileRevision) return
    file.value = candidate
    preview.value = URL.createObjectURL(candidate)
  } catch (error) { ElMessage.error(error.message || '无法读取图片，请重新上传') }
  finally {
    checkingFile.value = false
    if (eventOrFile.target) eventOrFile.target.value = ''
  }
}
async function uploadAndCheck() {
  if (!file.value) return ElMessage.warning('请先拍照或选择照片')
  if (!consent.value) return ElMessage.warning('请先确认照片使用授权')
  busy.value = true
  const revision = sessionRevision
  try {
    const form = new FormData()
    form.append('file', file.value)
    form.append('consent', 'true')
    const { data } = await api.post('/photos/upload', form)
    const { data: result } = await api.post('/ai/check', { photo_id: data.id })
    if (revision !== sessionRevision) return
    source.value = photo.value = data
    quality.value = result
    ElMessage[result.passed ? 'success' : 'warning'](result.passed ? '质检通过，可以继续裁剪和生成' : '请根据检测提示重拍或重传')
  } catch (error) { ElMessage.error(errorMessage(error)) }
  finally { busy.value = false }
}
async function crop() {
  busy.value = true
  const revision = sessionRevision
  try {
    const { data } = await api.post('/photos/crop', { photo_id: source.value.id, spec: spec.value })
    if (revision !== sessionRevision) return
    photo.value = data
    quality.value = data.quality
    if (preview.value.startsWith('blob:')) URL.revokeObjectURL(preview.value)
    preview.value = data.path
    ElMessage.success(`裁剪完成：${data.width} × ${data.height} 像素`)
  } catch (error) { ElMessage.error(errorMessage(error)) }
  finally { busy.value = false }
}
function restoreSource() {
  photo.value = source.value
  preview.value = source.value.path
  quality.value = source.value.quality
  // 上传返回值没有质检字段；首次质检后在下面的 watcher 中同步。
}
watch(quality, (result) => { if (source.value && photo.value?.id === source.value.id) source.value.quality = result })
async function submitTask() {
  if (!photo.value || !quality.value?.passed) return ElMessage.warning('请先通过照片质检')
  busy.value = true
  const revision = sessionRevision
  try {
    const { data } = await api.post('/tasks', {
      photo_id: photo.value.id, route: currentMode.value.route, template_id: templateId.value,
      params: { instruction: instruction.value, spec: spec.value, category: category.value, n: count.value, background: background.value },
    })
    if (revision === sessionRevision) router.push(`/tasks/${data.id}`)
  } catch (error) { ElMessage.error(errorMessage(error)) }
  finally { busy.value = false }
}
onBeforeUnmount(resetPhoto)
</script>

<template>
  <el-row :gutter="20">
    <el-col :xs="24" :md="7"><AccountPanel /></el-col>
    <el-col :xs="24" :md="17">
      <el-card header="1. 拍摄或上传照片" class="panel">
        <el-alert v-if="!session.loggedIn" title="请先登录，再拍照或上传照片" type="info" :closable="false" />
        <CameraCapture :disabled="locked" @capture="selectFile" />
        <el-divider />
        <label class="file-label">选择本地照片（JPG / PNG / WebP，≤10MB）<input type="file" accept="image/jpeg,image/png,image/webp" :disabled="locked" @change="selectFile" /></label>
        <p v-if="file">{{ file.name }}</p>
        <el-checkbox v-model="consent" class="consent-checkbox" :disabled="locked || !!photo">我确认照片为本人或已获授权，同意用于照片处理；选择云端路线时允许原图上云。</el-checkbox>
        <p><el-button type="primary" :disabled="locked || !file || !consent" :loading="busy" @click="uploadAndCheck">上传并检查照片</el-button><el-button :disabled="locked || !preview" @click="resetPhoto">清除 / 重新选择</el-button></p>
      </el-card>
      <el-card v-if="preview" header="2. 质检与构图裁剪" class="panel">
        <div class="preview">
          <PrivateImage :src="preview" alt="待处理照片预览" fit="contain" style="width: 100%; height: 440px" />
          <div v-for="(face, i) in quality?.faces || []" :key="i" class="face-box" :style="{ left: `${face.x / quality.metrics.width * 100}%`, top: `${face.y / quality.metrics.height * 100}%`, width: `${face.width / quality.metrics.width * 100}%`, height: `${face.height / quality.metrics.height * 100}%` }" />
        </div>
        <template v-if="quality">
          <el-alert :type="quality.passed ? 'success' : 'warning'" :title="quality.passed ? `质检通过，检测到 ${quality.face_count} 张正面人脸` : '照片不合格，请重拍或重传'" :closable="false" />
          <ul v-if="quality.issues.length"><li v-for="issue in quality.issues" :key="issue">{{ issue }}</li></ul>
          <p class="hint">本地检测用于筛查人脸数量、模糊和曝光，侧脸及遮挡检测可能有误差。裁剪仅调整构图与像素规格。</p>
          <el-select v-model="spec" :disabled="locked" style="width: 240px">
            <el-option label="一寸 · 25×35mm / 295×413px" value="one_inch" />
            <el-option label="二寸 · 35×49mm / 413×579px" value="two_inch" />
            <el-option label="小二寸 · 33×48mm / 390×567px" value="small_two_inch" />
            <el-option label="头像 · 512×512px" value="avatar" />
            <el-option label="肖像 · 600×800px" value="portrait" />
          </el-select>
          <el-button :disabled="locked || !source?.quality?.passed" @click="crop">自动构图裁剪</el-button>
          <el-button :disabled="locked || !photo || photo.id === source?.id" @click="restoreSource">恢复原图</el-button>
          <p v-if="photo">当前图片：{{ photo.width }} × {{ photo.height }} 像素</p>
        </template>
        <el-empty v-else description="照片已选择，请先上传并质检" />
      </el-card>
      <el-card header="3. 模板与生成路线" class="panel">
        <el-select v-model="category" placeholder="全部模板" clearable :disabled="locked"><el-option v-for="c in categories" :key="c" :label="categoryNames[c] || c" :value="c" /></el-select>
        <el-button :disabled="locked" @click="loadTemplates">刷新模板</el-button>
        <el-button :disabled="locked" @click="templateId = null">不使用模板</el-button>
        <el-empty v-if="!visibleTemplates.length" description="暂无上架模板，可直接输入编辑指令，或由管理员添加模板" :image-size="60" />
        <div class="templates">
          <div v-for="t in visibleTemplates" :key="t.id" class="template-card" :class="{ selected: templateId === t.id }">
            <button class="template" :disabled="locked" @click="templateId = t.id" :aria-pressed="templateId === t.id">
              <PrivateImage v-if="t.image_path" :src="t.image_path" fit="contain" />
              <span>{{ t.name }}</span><small>{{ categoryNames[t.category] || t.category }}</small>
            </button>
            <el-button v-if="t.image_path" :disabled="locked" :aria-label="`预览 ${t.name}`" @click="previewTemplate = t">预览大图</el-button>
          </div>
        </div>
        <el-form label-position="top">
          <el-form-item label="生成方案数量"><el-input-number v-model="count" :min="1" :max="4" :disabled="locked" /></el-form-item>
          <el-form-item v-if="selectedCategory === 'idphoto'" label="证件照底色"><el-radio-group v-model="background" :disabled="locked"><el-radio value="white">白底</el-radio><el-radio value="blue">蓝底</el-radio><el-radio value="red">红底</el-radio></el-radio-group><p>多方案依次尝试不同底色；第四方案调整光照。换底需要真实抠图服务。</p></el-form-item>
          <el-form-item v-if="selectedCategory !== 'idphoto'" label="生成路线"><el-radio-group v-model="route" :disabled="locked"><el-radio value="cloud">云端 · Qwen API</el-radio><el-radio value="local">本地 · 扩散模型</el-radio></el-radio-group></el-form-item>
          <el-alert v-else title="证件照使用本地抠图与规格合成，不调用千问模型。" type="info" :closable="false" />
          <el-alert v-if="selectedMock" title="此路线当前为模拟模式：复制原图用于联调，尚无真实 AI 编辑效果。" type="warning" :closable="false" />
          <el-form-item label="编辑指令"><el-input v-model="instruction" type="textarea" :maxlength="2000" show-word-limit :disabled="locked" placeholder="例如：将背景换成校园，保持人物身份特征。留空则使用模板指令。" /></el-form-item>
          <el-button type="primary" :disabled="locked || !quality?.passed" :loading="busy" @click="submitTask">提交生成任务</el-button>
        </el-form>
      </el-card>
      <el-dialog :model-value="!!previewTemplate" :title="previewTemplate?.name" @close="previewTemplate = null" width="min(90vw, 700px)">
        <PrivateImage v-if="previewTemplate" :src="previewTemplate.image_path" fit="contain" style="width: 100%; max-height: 70vh" />
      </el-dialog>
    </el-col>
  </el-row>
</template>
<style scoped>
.panel { margin-bottom: 20px; }
.file-label { display: grid; gap: 12px; margin-bottom: 16px; }
.preview { position: relative; width: fit-content; max-width: 100%; margin: 0 auto 16px; }
.preview img { display: block; width: auto; max-width: 100%; max-height: 440px; }
.face-box { position: absolute; border: 2px solid #21a366; box-sizing: border-box; pointer-events: none; }
.hint { color: #606266; font-size: 13px; }
.templates { display: flex; gap: 12px; flex-wrap: wrap; margin: 16px 0; }
.consent-checkbox { max-width: 100%; height: auto; align-items: flex-start; white-space: normal; }
:deep(.consent-checkbox .el-checkbox__label) { white-space: normal; line-height: 1.5; overflow-wrap: anywhere; }
.template-card { display: grid; gap: 8px; width: 150px; padding: 10px; border: 2px solid #ddd; border-radius: 8px; }
.template-card.selected { border-color: #409eff; }
.template { display: grid; gap: 8px; padding: 0; border: 0; background: white; cursor: pointer; }
.template .el-image { height: 120px; }
.template small { color: #666; }
@media (max-width: 768px) { .panel { margin-top: 16px; } }
</style>
