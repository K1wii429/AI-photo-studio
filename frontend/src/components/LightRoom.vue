<script setup>
import { ref, computed, shallowRef } from 'vue'
import { Sun, ArrowUpRight, RotateCcw, Columns2 } from 'lucide-vue-next'
import { gels, lightDirection, lightPrompt, slides, createWith } from '../lib/looks'

const sample = slides.find(item => item.id === 'noir')
const x = ref(30), y = ref(32), gel = shallowRef(gels[0]), power = ref(60)
const split = ref(42), compare = ref(false), canvas = ref()
const direction = computed(() => lightDirection(x.value, y.value))
const query = computed(() => ({
  ...createWith(sample).query, gel:gel.value.id,
  x:String(x.value), y:String(y.value), power:String(power.value)
}))
const prompt = computed(() => lightPrompt(query.value))
const clamp = value => Math.max(7,Math.min(93,Math.round(value)))
function move(e) {
  const rect = canvas.value.getBoundingClientRect()
  x.value = clamp((e.clientX - rect.left) * 100 / rect.width)
  y.value = clamp((e.clientY - rect.top) * 100 / rect.height)
}
function drag(e) {
  if (compare.value || e.button !== 0 || !e.isPrimary) return
  e.currentTarget.setPointerCapture(e.pointerId)
  move(e)
}
function nudge(e) {
  if (!['ArrowDown','ArrowUp','ArrowLeft','ArrowRight'].includes(e.key)) return
  e.preventDefault()
  x.value = clamp(x.value + (e.key === 'ArrowLeft' ? -5 : e.key === 'ArrowRight' ? 5 : 0))
  y.value = clamp(y.value + (e.key === 'ArrowUp' ? -5 : e.key === 'ArrowDown' ? 5 : 0))
}
function reset() {
  x.value = 30; y.value = 32; gel.value = gels[0]; power.value = 60; split.value = 42; compare.value = false
}
</script>
<template>
  <section class="lab" aria-label="光影实验室">
    <div class="wrap">
      <div ref="canvas" class="test-print" :class="{ comparing:compare }"
        :style="{'--x':x+'%', '--y':y+'%', '--gel':gel.color, '--level':power/100, '--cut':(compare?split:0)+'%'}"
        @pointerdown="drag" @pointermove="!compare && $event.currentTarget.hasPointerCapture($event.pointerId) && move($event)">
        <img :src="sample.image" loading="lazy" alt="黑金肖像布光示意" draggable="false">
        <div class="light"/>
        <button v-if="!compare" class="source" aria-label="移动光源，使用方向键微调" @keydown="nudge"><Sun/></button>
        <template v-else>
          <div class="rule"/>
          <span class="label">原图</span><span class="label right">补光</span>
          <input type="range" min="4" max="96" v-model.number="split" aria-label="样片前后对比分界">
        </template>
      </div>
      <div class="lighting-controls">
        <h2>光影实验室</h2>
        <p>{{compare ? '左右滑动分界线，对比补光前后的样片。' : '拖动光源，试试不同方向的补光。'}}</p>
        <div class="gels">
          <button v-for="g in gels" :key="g.id" :aria-pressed="gel === g" @click="gel=g">
            <i :style="{background:g.color}"/>{{g.name}}
          </button>
        </div>
        <label>补光强度 <span>{{direction}} · {{power}}%</span>
          <input v-model.number="power" type="range" min="0" max="100">
        </label>
        <div class="lab-tools">
          <button :aria-pressed="compare" @click="compare=!compare"><Columns2 :size="17"/>{{compare?'继续调光':'前后对比'}}</button>
          <button @click="reset"><RotateCcw :size="16"/>重置</button>
        </div>
        <RouterLink view-transition class="button primary" :to="{path:'/studio',query}">
          {{prompt ? '用这束光创作' : '用原样片创作'}}<ArrowUpRight :size="18"/>
        </RouterLink>
        <small>样片仅模拟补光效果，所选光线会写入创作描述。</small>
      </div>
    </div>
  </section>
</template>
<style scoped>
.lab { background: linear-gradient(140deg, #090e17, #101b2d); border-top: 1px solid var(--line); border-bottom: 1px solid var(--line); padding: clamp(56px,6.5vw,112px) 0 }
.wrap { display:grid; grid-template-columns: 1.25fr 1fr; gap: 7%; align-items: center }
.test-print { position: relative; isolation:isolate; cursor:crosshair; overflow:hidden; border-radius:26px; border: 1px solid var(--line); box-shadow: 0 24px 60px rgba(2, 6, 14, 0.52); touch-action:pan-y; user-select:none }
.test-print img { width:100%; aspect-ratio:1.24; object-position: 68% center; pointer-events:none }
.light {
  position:absolute; inset:0; pointer-events:none; opacity:var(--level);
  background:radial-gradient(ellipse 76% 80% at var(--x) var(--y), var(--gel) 0%, transparent 88%);
  mix-blend-mode:screen; clip-path:inset(0 0 0 var(--cut));
}
.source { position:absolute; left:var(--x); top:var(--y); transform:translate(-50%,-50%); touch-action:none;
  background:#171e2638; border:1px solid white; border-radius:50%; display:grid; place-items:center; cursor:grab;
  box-shadow:0 0 0 7px #ffffff22,0 0 28px var(--gel); width:46px; height:46px; color:white }
.source:active { cursor:grabbing; background:#19263999 }
.rule { position:absolute; top:0; bottom:0; left:var(--cut); background:white; width:2px }
.rule::after { content:"‹ ›"; position:absolute; top:50%; background:white; color:black; border-radius:30px; text-align:center; line-height:38px; width:38px; transform:translate(-50%,-50%) }
.label { position:absolute; top:22px; left:22px; font-size:14px; text-shadow:0 1px 4px #000 }
.label.right { left:auto; right:22px }
.test-print input { position:absolute; inset:0 -4%; width:108%; height:100%; margin:0; opacity:0 }
.test-print:focus-within { outline: 2px solid var(--accent); outline-offset: 4px }
.lighting-controls { max-width:460px }
.lighting-controls p,small { color:#c3cdd9; font-size:15px; margin:14px 0 27px }
.gels { display:grid; grid-template-columns: repeat(4,1fr); gap:9px }
.gels button { height:46px; background:#ffffff08; border:1px solid #ffffff26; border-radius:14px; font-size:14px; transition:background .25s,border-color .25s }
.gels i { display:inline-block; vertical-align:middle; width:14px; height:14px; margin-right:9px; border-radius:50% }
.gels [aria-pressed=true] { background:rgba(200, 228, 255, 0.16); border-color:var(--accent-warm) }
label { display:block; font-size:14px; margin:26px 0 8px }
label span { float:right; color:var(--accent) }
label input { display:block; margin:12px 0 0; height:24px }
.lab-tools { display:flex; gap:25px; margin-bottom:22px }
.lab-tools button { display:flex; align-items:center; gap:8px; padding:0; font-size:14px; min-height:40px }
.lab-tools button:hover,.lab-tools button[aria-pressed=true] { color:var(--accent) }
small { display:block; font-size:13px; margin:16px 0 0; line-height:1.6 }
@media(max-width:1050px) {
  .wrap { gap: 4%; grid-template-columns: 1fr 1fr }
  .test-print img { aspect-ratio:.9 }
  .gels i { margin-right:5px; width:12px; height:12px }
}
@media(max-width:790px) {
  .wrap { grid-template-columns: 1fr; gap:28px }
  .test-print img { aspect-ratio:1.22 }
  .lighting-controls { max-width:100% }
  .gels { gap:5px }
  .gels button { padding-inline: 1px; font-size:13px }
}

.lighting-controls .button { width:100% }
@media(max-height:720px) and (max-width:740px) {
  .wrap { gap:18px }
  .test-print img { max-height:37svh }
  .lighting-controls .edition { display:none }
  .lighting-controls h2 { margin-top:0; font-size:24px }
  .lighting-controls p { font-size:14px; margin:6px 0 12px }
  label { margin:14px 0 4px }
  .lab-tools { margin-bottom:10px }
}
</style>
