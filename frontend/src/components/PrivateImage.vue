<script setup>
import { ref, watch, onBeforeUnmount } from 'vue'
import { assetBlob, session } from '../api'
const props = defineProps({ src: { type: String, default: '' } })
const url = ref('')
const failed = ref(false)
let revision = 0
function release() {
  if (url.value.startsWith('blob:') && url.value !== props.src) URL.revokeObjectURL(url.value)
  url.value = ''
}
watch(() => [props.src, session.loggedIn], async () => {
  const current = ++revision
  release(); failed.value = false
  if (!props.src) return
  if (!session.loggedIn) return
  if (!props.src.startsWith('/files/')) { url.value = props.src; return }
  try {
    const blob = await assetBlob(props.src)
    if (current === revision) url.value = URL.createObjectURL(blob)
  } catch { if (current === revision) failed.value = true }
}, { immediate: true })
onBeforeUnmount(() => { revision++; release() })
</script>
<template>
  <el-image :src="url" v-bind="$attrs"><template #error><span>{{ failed ? '图片加载失败' : '正在加载…' }}</span></template></el-image>
</template>
