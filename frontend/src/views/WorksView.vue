<script setup>
import { onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import api, { errorMessage, session } from '../api'
import PrivateImage from '../components/PrivateImage.vue'
const router = useRouter()
const works = ref([]), category = ref(''), busy = ref(false)
const categories = { general: '其他', idphoto: '证件照', professional: '职业照', portrait: '写真', avatar: '头像', graduation: '毕业照', background: '背景' }
let revision = 0
async function load() {
  const current = ++revision
  busy.value = true
  try {
    const { data } = await api.get('/works', { params: { category: category.value || undefined } })
    if (current === revision && session.loggedIn) works.value = data
  } catch (error) { ElMessage.error(errorMessage(error, '加载失败')) }
  finally { if (current === revision) busy.value = false }
}
async function remove(id) {
  try {
    await ElMessageBox.confirm('删除此作品版本？其他版本仍将保留。', '删除作品', { type: 'warning' })
    await api.delete(`/works/${id}`)
    works.value = works.value.filter(w => w.id !== id)
  } catch (error) { if (error !== 'cancel' && error !== 'close') ElMessage.error(errorMessage(error)) }
}
watch(category, load)
watch(() => session.loggedIn, loggedIn => { if (!loggedIn) { revision++; works.value = []; router.replace('/') } })
onMounted(load)
</script>
<template>
  <p><el-select v-model="category" aria-label="筛选作品分类" placeholder="全部作品" style="width: 180px"><el-option value="" label="全部作品" /><el-option v-for="(label, value) in categories" :key="value" :value="value" :label="label" /></el-select><el-button :loading="busy" @click="load">刷新相册</el-button></p>
  <el-row :gutter="16">
    <el-col v-for="w in works" :key="w.id" :xs="24" :sm="12" :lg="6" style="margin-bottom: 16px">
      <el-card :header="w.title">
        <PrivateImage :src="w.image_path" fit="contain" style="width: 100%; height: 220px" />
        <p>{{ categories[w.category] || w.category }} · 方案 {{ w.result_index + 1 }}<span v-if="w.source_work_id"> · 编辑版本</span></p>
        <template #footer><el-button size="small" @click="router.push(`/works/${w.id}`)">查看 / 编辑 / 下载</el-button><el-button size="small" type="danger" plain @click="remove(w.id)">删除</el-button></template>
      </el-card>
    </el-col>
    <el-empty v-if="!works.length && !busy" description="当前分类暂无作品，去工作台生成吧" style="width: 100%" />
  </el-row>
</template>
