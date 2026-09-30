<script setup>
import { ref, onBeforeUnmount, watch, nextTick } from 'vue'
import { ElMessage } from 'element-plus'

const props = defineProps({ disabled: Boolean })
const emit = defineEmits(['capture'])
const video = ref(null)
const active = ref(false)
const opening = ref(false)
let stream = null
let revision = 0
function close() {
  revision++
  stream?.getTracks().forEach((track) => track.stop())
  stream = null
  active.value = false
}
async function open() {
  if (!navigator.mediaDevices?.getUserMedia) return ElMessage.warning('浏览器不支持摄像头，请使用 HTTPS 或 localhost，或上传照片')
  opening.value = true
  const current = ++revision
  try {
    const acquired = await navigator.mediaDevices.getUserMedia({ video: { facingMode: 'user', width: { ideal: 1280 }, height: { ideal: 960 } }, audio: false })
    if (current !== revision || props.disabled) {
      acquired.getTracks().forEach((track) => track.stop())
      return
    }
    stream = acquired
    active.value = true
    await nextTick()
    video.value.srcObject = stream
    await video.value.play()
  } catch (error) {
    close()
    ElMessage.error(error.name === 'NotAllowedError' ? '摄像头权限被拒绝，请在浏览器设置允许访问，或上传照片' : '摄像头无法打开，请检查设备是否被占用，或上传照片')
  } finally { opening.value = false }
}
function capture() {
  if (!video.value?.videoWidth || props.disabled) return
  const canvas = document.createElement('canvas')
  canvas.width = video.value.videoWidth
  canvas.height = video.value.videoHeight
  canvas.getContext('2d').drawImage(video.value, 0, 0)
  canvas.toBlob((blob) => {
    if (blob) emit('capture', new File([blob], 'camera.jpg', { type: 'image/jpeg' }))
    close()
  }, 'image/jpeg', 0.95)
}
watch(() => props.disabled, (disabled) => { if (disabled) close() })
onBeforeUnmount(close)
</script>
<template>
  <div>
    <p class="guide">面向镜头，保持单人入镜；露出完整脸部和肩部，避免遮挡、逆光和模糊。拍照后可重新打开摄像头重拍。</p>
    <div v-if="active" class="camera"><video ref="video" autoplay playsinline muted /><div class="frame" /></div>
    <el-button v-if="!active" :loading="opening" :disabled="disabled" @click="open">打开摄像头 / 重拍</el-button>
    <template v-else><el-button type="primary" :disabled="disabled" @click="capture">拍照</el-button><el-button @click="close">关闭摄像头</el-button></template>
  </div>
</template>
<style scoped>
.guide { color: #606266; line-height: 1.7; }
.camera { position: relative; max-width: 600px; margin-bottom: 12px; }
video { display: block; width: 100%; border-radius: 8px; }
.frame { position: absolute; width: 35%; height: 65%; top: 10%; left: 32.5%; border: 2px dashed white; border-radius: 40%; pointer-events: none; }
</style>
