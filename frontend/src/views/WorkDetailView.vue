<script setup>
import { ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import api, { errorMessage, saveBlob } from '../api'
import ImageEditor from '../components/ImageEditor.vue'
const route = useRoute(), router = useRouter()
const work = ref(null), loading = ref(false), title = ref(''), category = ref('general')
const categories = { general: '其他', idphoto: '证件照', professional: '职业照', portrait: '写真', avatar: '头像', graduation: '毕业照', background: '背景' }
let revision = 0
watch(() => route.params.id, async () => {
  const current = ++revision
  work.value = null
  try {
    const { data } = await api.get(`/works/${route.params.id}`)
    if (current !== revision) return
    work.value = data; title.value = data.title; category.value = data.category
  } catch (error) { ElMessage.error(errorMessage(error)) }
}, { immediate: true })
async function update() {
  try { work.value = (await api.put(`/works/${work.value.id}`, { title: title.value, category: category.value })).data; ElMessage.success('作品信息已保存') }
  catch (error) { ElMessage.error(errorMessage(error)) }
}
async function download(variant, share = false) {
  loading.value = true
  try {
    const { data } = await api.get(`/works/${work.value.id}/download`, { params: { variant }, responseType: 'blob' })
    const extension = data.type === 'image/png' ? 'png' : 'jpg'
    const file = new File([data], `AI照相馆-${work.value.id}-${variant}.${extension}`, { type: data.type })
    if (share && navigator.canShare?.({ files: [file] })) await navigator.share({ files: [file], title: title.value })
    else saveBlob(data, file.name)
  } catch (error) { if (error.name !== 'AbortError') ElMessage.error(errorMessage(error)) }
  finally { loading.value = false }
}
</script>
<template>
  <el-button @click="router.push('/works')">返回相册</el-button>
  <el-card v-if="work" header="作品详情与重新编辑" style="margin-top: 16px">
    <el-input v-model="title" :maxlength="100" aria-label="作品名称" />
    <p><el-select v-model="category" aria-label="作品分类"><el-option v-for="(label, value) in categories" :key="value" :value="value" :label="label" /></el-select><el-button @click="update">保存名称与分类</el-button></p>
    <p><el-button :loading="loading" @click="download('hd')">高清下载</el-button><el-button v-if="work.category === 'idphoto'" :loading="loading" @click="download('sheet')">六寸排版下载</el-button><el-button :loading="loading" @click="download('share', true)">分享 / 下载分享图</el-button></p>
    <p>分享图带 AI照相馆水印；高清文件保留原始结果。编辑将另存版本。</p>
    <ImageEditor :work="work" @saved="value => { ElMessage.success('新版本已保存'); router.replace(`/works/${value.id}`) }" />
  </el-card>
  <el-empty v-else description="正在加载作品…" />
</template>
