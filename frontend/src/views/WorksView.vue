<script setup>
// 我的作品（F26 相册 / F27 下载分享 / F28 下单入口）
// 成员C：下载/分享按钮；成员D：下单按钮跳订单流程
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import api from '../api'

const works = ref([])

async function load() {
  try {
    const { data } = await api.get('/works')
    works.value = data
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '加载失败')
  }
}

async function remove(id) {
  try {
    await api.delete(`/works/${id}`)
    works.value = works.value.filter((w) => w.id !== id)
  } catch (e) {
    ElMessage.error('删除失败')
  }
}

onMounted(load)
</script>

<template>
  <el-row :gutter="16">
    <el-col v-for="w in works" :key="w.id" :span="6" style="margin-bottom: 16px">
      <el-card :header="w.title">
        <el-image :src="w.image_path" fit="contain" style="width: 100%; height: 220px" />
        <template #footer>
          <el-button size="small" tag="a" :href="w.image_path" download>下载原图</el-button>
          <el-button size="small" type="danger" plain @click="remove(w.id)">删除</el-button>
        </template>
      </el-card>
    </el-col>
    <el-empty v-if="!works.length" description="还没有作品，去工作台生成一张吧" style="width: 100%" />
  </el-row>
</template>
