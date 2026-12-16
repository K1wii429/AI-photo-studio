<script setup>
import { ref, onMounted, onBeforeUnmount } from 'vue'
import Dialog from '../../pages/user/Dialog.vue'
import { request } from '../../live/api'
import { createCameraSession } from '../../lib/cameraSession'

const emit = defineEmits(['close', 'capture'])
const video = ref(null), opening = ref(true), error = ref(''), countdown = ref(0)
const captured = ref(null), capturedUrl = ref(''), guidance = ref(null), detecting = ref(false)
const camera = createCameraSession(() => navigator.mediaDevices.getUserMedia({
  video: { facingMode:'user', width:{ideal:1280}, height:{ideal:960} }, audio:false,
}))
let alive = true, generation = 0, guidanceTimer, countTimer, guidanceController
function stop() {
  generation++
  clearTimeout(guidanceTimer); clearTimeout(countTimer)
  guidanceController?.abort(); detecting.value = false
  countdown.value = 0; camera.stop()
}
function close() {stop();emit('close')}
function frame() {
  const source = video.value
  if (!source?.videoWidth || !source.videoHeight) return null
  const canvas = document.createElement('canvas')
  canvas.width = source.videoWidth;canvas.height = source.videoHeight
  canvas.getContext('2d').drawImage(source,0,0)
  return canvas
}
async function inspect() {
  if (!alive || captured.value || countdown.value) return
  const canvas = frame()
  if (!canvas) {guidanceTimer=setTimeout(inspect,600);return}
  const expected = generation
  const blob = await new Promise(resolve=>canvas.toBlob(resolve,'image/jpeg',.8))
  if (!alive || generation!==expected || !blob || captured.value) return
  guidanceController = new AbortController();detecting.value=true
  try {
    const body = new FormData();body.append('file',blob,'camera-guidance.jpg')
    const result = await request('/photos/guidance',{method:'POST',body,signal:guidanceController.signal})
    if (alive && generation===expected) guidance.value=result
  } catch (cause) {
    if (alive && generation===expected && cause.name!=='AbortError') {
      guidance.value={passed:false,issues:[cause.message || '暂时无法检测，拍摄后仍会进行照片质检']}
    }
  } finally {
    if (alive && generation===expected) {
      detecting.value=false
      if (!captured.value) guidanceTimer=setTimeout(inspect,1500)
    }
  }
}
async function open() {
  if (!navigator.mediaDevices?.getUserMedia) {opening.value=false;error.value='当前浏览器无法使用摄像头，请使用 HTTPS 或 localhost，或改用上传。';return}
  const expected=++generation
  try {
    const stream=await camera.open()
    if (!alive || generation!==expected || !stream) return
    video.value.srcObject=stream
    await video.value.play()
    if (alive && generation===expected) {opening.value=false;inspect()}
  } catch (cause) {
    if (!alive || generation!==expected) return
    camera.stop();opening.value=false
    error.value=cause.name==='NotAllowedError'?'摄像头权限被拒绝，请在浏览器允许访问，或改用上传。':'摄像头无法打开，请检查设备是否被占用，或改用上传。'
  }
}
async function takePhoto() {
  const canvas=frame()
  if (!canvas || captured.value) {error.value='镜头尚未就绪，请稍后拍摄。';return}
  const expected=generation
  const blob=await new Promise(resolve=>canvas.toBlob(resolve,'image/jpeg',.95))
  if (!alive || generation!==expected || !blob) return
  captured.value=new File([blob],'camera.jpg',{type:'image/jpeg'})
  capturedUrl.value=URL.createObjectURL(blob)
  stop()
}
function startCountdown() {
  if (opening.value || captured.value || countdown.value) return
  error.value='';countdown.value=3
  function tick() {
    if (!alive) return
    countdown.value--
    if (countdown.value) countTimer=setTimeout(tick,1000)
    else takePhoto()
  }
  countTimer=setTimeout(tick,1000)
}
function retake() {
  stop();URL.revokeObjectURL(capturedUrl.value);capturedUrl.value='';captured.value=null
  guidance.value=null;error.value='';opening.value=true;open()
}
function usePhoto() {if(captured.value) {emit('capture',captured.value);close()}}
onMounted(open)
onBeforeUnmount(()=>{alive=false;stop();if(capturedUrl.value)URL.revokeObjectURL(capturedUrl.value)})
</script>
<template>
 <Dialog title="拍摄照片" @close="close">
  <p class="muted camera-privacy">画面仅在本机服务中实时检测，不保存、不上传云端。面向镜头、露出完整五官，保持单人入镜。</p>
  <div class="camera-frame">
   <img v-if="captured" :src="capturedUrl" alt="拍摄照片待确认" />
   <video v-else ref="video" autoplay playsinline muted aria-label="摄像头实时画面" />
   <div v-if="!captured" :class="['camera-face-guide',{aligned:guidance?.passed}]" aria-hidden="true" />
   <strong v-if="countdown" :key="countdown" class="camera-countdown" role="status" aria-live="assertive">{{countdown}}</strong>
  </div>
  <p v-if="opening && !error" class="notice" role="status">正在打开摄像头，可随时关闭此窗口。</p>
  <p v-if="error" class="creation-error" role="alert">{{error}}</p>
  <div v-if="guidance && !captured" class="camera-guidance" role="status" aria-live="polite">
   <p v-if="guidance.passed">位置、距离与光线合适，可以保持姿势拍摄。</p>
   <ul v-else><li v-for="issue in guidance.guidance || guidance.issues" :key="issue">{{issue}}</li></ul>
   <small v-if="guidance.face_count!==undefined">检测到 {{guidance.face_count}} 张人脸{{detecting?' · 检测中':''}}</small>
  </div>
  <div class="row-actions">
   <template v-if="captured"><button class="button secondary" @click="retake">重新拍摄</button><button class="button primary" @click="usePhoto">确认使用照片</button></template>
   <button v-else class="button primary" :disabled="opening || !!error || countdown>0" @click="startCountdown">{{countdown?`${countdown} 秒后拍摄`:'3 秒倒计时拍摄'}}</button>
  </div>
 </Dialog>
</template>
<style scoped>
.camera-privacy{font-size:13px;line-height:1.8}.camera-frame{position:relative;min-height:180px;background:#101413;border-radius:12px;overflow:hidden}.camera-frame video,.camera-frame img{display:block;width:100%;max-height:55vh;object-fit:contain}.camera-face-guide{position:absolute;left:30%;top:8%;width:40%;height:72%;border:2px dashed #ffffffb0;border-radius:46%;pointer-events:none;transition:transform .42s var(--ease),box-shadow .45s}.camera-countdown{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);font-size:72px;color:white;text-shadow:0 2px 12px #000}.camera-guidance{font-size:13px;line-height:1.8;padding:12px 0}.camera-guidance ul{padding-left:20px}.creation-error{line-height:1.8}

.camera-face-guide.aligned { border: 2px solid #98ffd4; transform: scale(.985); box-shadow: 0 0 15px #89ffcd38, inset 0 0 14px #89ffcd38 }
.camera-guidance li:first-child { color: #ffe3b9; font-size: 15px; font-weight: 550 }
.camera-guidance p { color: #98ffd4; font-weight: 550 }
.camera-countdown { animation:count-in .48s var(--ease) }
@keyframes count-in { from { transform: translate(-50%,-50%) scale(1.25); opacity:.35 } }
</style>
