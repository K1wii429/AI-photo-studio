<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { Eye, Columns2, ChevronsLeftRight } from 'lucide-vue-next'
import PrivateImage from '../../live/PrivateImage.vue'

const props = defineProps({
  preview: String, before: String, source: String, zoom: Number, rendering: Boolean, dirty: Boolean,
})

const split = ref(50)
const compare = ref(false)
const editedLoaded = ref(false)
const originalLoaded = ref(false)
const pairLoaded = computed(() => editedLoaded.value && originalLoaded.value)
const ready = computed(() => !props.rendering && pairLoaded.value)
const hold = ref(null)
const showingOriginal = computed(() => hold.value !== null)
const division = computed(() => showingOriginal.value ? 100 : compare.value && pairLoaded.value ? split.value : 0)
const status = computed(() => {
  if (props.rendering) return '预览更新中…'
  if (showingOriginal.value) return '原图 · 保持当前裁剪'
  if (!props.preview) return '预览不可用'
  return props.dirty ? '修改尚未保存' : '已保存版本'
})

function release() { hold.value = null }
function pressPointer(event) {
  if (!ready.value || !event.isPrimary || event.button !== 0 || showingOriginal.value) return
  event.currentTarget.setPointerCapture(event.pointerId)
  hold.value = event.pointerId
}
function releasePointer(event) {
  if (hold.value === event.pointerId) release()
}
function blurButton(event) {
  // Pressing the image moves focus away from the button after pointerdown.
  if (showingOriginal.value && (typeof hold.value === 'string' || event.currentTarget.hasPointerCapture(hold.value))) release()
}
function pressKey(event) {
  if (event.key !== ' ' && event.key !== 'Enter') return
  event.preventDefault()
  if (!event.repeat && ready.value && !showingOriginal.value) hold.value = event.key
}
function releaseKey(event) {
  if (event.key === hold.value || event.key === 'Escape') release()
}
function startSplit(event) {
  if (ready.value && event.isPrimary && event.button === 0) {
    event.currentTarget.setPointerCapture(event.pointerId)
  }
}
function dragSplit(event) {
  if (!ready.value || !event.currentTarget.hasPointerCapture(event.pointerId)) return
  // The photo and divider share a transformed parent. Its rect includes the zoom.
  const { left, width } = event.currentTarget.parentElement.getBoundingClientRect()
  split.value = Math.max(0, Math.min(100, Math.round(100 * (event.clientX - left) / width)))
}

watch(() => [props.preview, props.before], () => {
  editedLoaded.value = originalLoaded.value = false
  release()
})
watch(ready, value => { if (!value) release() })
onMounted(() => {
  window.addEventListener('blur', release)
  document.addEventListener('visibilitychange', release)
})
onBeforeUnmount(() => {
  window.removeEventListener('blur', release)
  document.removeEventListener('visibilitychange', release)
})
</script>

<template>
  <div class="canvas-stage" :aria-busy="rendering">
    <div class="canvas-holder live-canvas" :style="{ transform: 'scale(' + zoom / 100 + ')' }"
      :class="{ 'can-compare': ready }"
      @pointerdown="pressPointer" @pointerup="releasePointer" @pointercancel="releasePointer"
      @lostpointercapture="releasePointer" @contextmenu.prevent>
      <!-- Clip both layers so transparent areas never show pixels from the other image. -->
      <img v-if="preview" :src="preview" alt="编辑结果预览" draggable="false"
        :style="{ clipPath: 'inset(0 0 0 ' + division + '%)' }" @load="editedLoaded = true">
      <PrivateImage v-else :src="source" alt="已保存的作品" />
      <img v-if="before" class="original" :src="before" alt="相同裁剪的原始照片对比" draggable="false"
        :aria-hidden="!division" :style="{ clipPath: 'inset(0 ' + (100 - division) + '% 0 0)' }"
        @load="originalLoaded = true">
      <div v-if="pairLoaded && compare && !showingOriginal" class="compare-divider"
        :style="{ left: split + '%', transform: 'scaleX(' + 100 / zoom + ')' }" aria-hidden="true"
        @pointerdown.stop="startSplit" @pointermove="dragSplit">
        <ChevronsLeftRight :size="18" :style="{ transform: 'scaleY(' + 100 / zoom + ')' }" />
      </div>
    </div>
  </div>
  <div class="compare-controls">
    <button type="button" class="peek" :aria-pressed="showingOriginal" :disabled="!ready"
      title="按住按钮、照片或空格键查看相同裁剪的原图"
      @pointerdown="pressPointer" @pointerup="releasePointer" @pointercancel="releasePointer"
      @lostpointercapture="releasePointer" @contextmenu.prevent @blur="blurButton"
      @keydown="pressKey" @keyup="releaseKey">
      <Eye :size="17" />按住看原图
    </button>
    <label class="split-toggle">
      <input v-model="compare" type="checkbox" :disabled="!ready">
      <Columns2 :size="16" />左右对比
    </label>
    <input v-if="compare" v-model.number="split" type="range" aria-label="前后对比分界位置"
      :aria-valuetext="'左侧原图 ' + split + '%，右侧编辑结果 ' + (100 - split) + '%'"
      min="0" max="100" :disabled="!ready || showingOriginal">
    <span class="image-meta" role="status">{{ status }}</span>
  </div>
</template>

<style scoped>
.canvas-stage {
  --stage: clamp(320px, 100svh - 390px, 660px);
  height: var(--stage);
  background: #0e1011;
}
.live-canvas {
  user-select: none;
  -webkit-user-select: none;
  -webkit-touch-callout: none;
  transition: transform .2s cubic-bezier(.2,.8,.3,1);
}
.live-canvas.can-compare { cursor: pointer }
.live-canvas > img { max-height: calc(var(--stage) * .9) }
.live-canvas > .original {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
}
.compare-divider {
  width: 44px;
  margin-left: -22px;
  display: grid;
  place-items: center;
  cursor: ew-resize;
  touch-action: none;
  background: linear-gradient(90deg, transparent 21px, #fff 21px 23px, transparent 23px);
}
.compare-divider svg {
  width: 34px;
  height: 34px;
  padding: 6px;
  border-radius: 50%;
  color: #0e1722;
  background: #fff;
  box-shadow: 0 3px 14px #0004;
}
.compare-controls { padding: 12px 16px; gap: 12px }
.peek, .split-toggle {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  min-height: 42px;
  padding: 0 15px;
  font-size: 13px;
  border-radius: 100px;
  border: 1px solid #fff3;
  background: linear-gradient(#ffffff17,#ffffff09);
  box-shadow: inset 0 1px #fff1;
  user-select: none;
  -webkit-user-select: none;
  transition: transform .18s, background-color .18s, border-color .18s;
}
.peek { touch-action: none; -webkit-touch-callout: none }
.peek[aria-pressed=true], .split-toggle:has(input:checked) {
  color: var(--accent);
  border-color: currentColor;
  background-color: color-mix(in srgb, var(--accent) 8%, transparent);
}
.peek[aria-pressed=true] { transform: scale(.96) }
.split-toggle { cursor: pointer; position: relative }
.split-toggle input { position: absolute; inset: 0; width: 100%; height: 100%; margin: 0; opacity: 0; cursor: inherit }
.split-toggle:has(input:focus-visible) { outline: 2px solid var(--accent); outline-offset: 4px }
.split-toggle:has(input:disabled) { cursor: not-allowed; opacity: .45 }
.compare-controls input[type=range] { margin: 0; flex: 1 0 120px; max-width: 240px; height: 30px }
.image-meta { font-size: 13px; color: var(--muted); width: auto }
@media (hover:hover) {
  .peek:enabled:hover, .split-toggle:has(input:enabled):hover { border-color: currentColor }
}
@media (max-width:750px) {
  .canvas-stage { --stage: clamp(245px, 100svh - 420px, 430px) }
  .compare-controls { gap: 10px; padding: 12px }
  .peek, .split-toggle { flex: 1 0 auto; padding: 0 10px }
  .compare-controls input[type=range] { order: 1; min-width: 100% }
  .image-meta { width: 100%; text-align: center }
}
@media (max-width:360px) {
  .canvas-stage { --stage: clamp(220px, 100svh - 515px, 330px) }
}
@media (prefers-reduced-motion:reduce) {
  .peek[aria-pressed=true] { transform: none }
  .peek, .live-canvas, .split-toggle { transition: none }
}
</style>
