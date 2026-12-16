<script setup>
import { ref } from 'vue'
import { ArrowUpRight, ChevronsLeftRight, Columns2 } from 'lucide-vue-next'
import Dialog from '../../pages/user/Dialog.vue'
import { coast } from '../../lib/looks'

const props = defineProps({ initiallyOpen: Boolean, disabled: Boolean })
const emit = defineEmits(['apply'])
const open = ref(props.initiallyOpen)
const split = ref(50)
function apply() {
  open.value = false
  emit('apply', coast)
}
</script>

<template>
  <button type="button" class="show-sample" aria-haspopup="dialog" @click="open=true">
    <Columns2 :size="16" />千问样片对比
  </button>
  <Teleport to="body">
    <Dialog v-if="open" title="从影棚到海边" @close="open=false">
      <div class="example">
        <div class="print" :style="{ '--split': split+'%' }">
          <img :src="coast.image" alt="千问生成的海边暮色人像，深色高领针织衫" draggable="false">
          <img class="before" src="/images/profile.webp" alt="原始样片，灰底西装职业照" draggable="false">
          <div class="line"><ChevronsLeftRight :size="34"/></div>
          <input type="range" min="0" max="100" v-model.number="split"
            aria-label="千问样片前后对比分界" :aria-valuetext="'左侧原图 '+split+'%，右侧生成图 '+(100-split)+'%'">
          <span v-show="split > 22">原图</span><span v-show="split < 76">生成后</span>
        </div>
        <div class="caption">
          <small>TokenDance · Qwen Image 2.1 Pro</small>
          <h3>{{coast.name}}</h3>
          <p class="prompt">{{coast.prompt}}</p>
          <button type="button" class="button primary" :disabled="disabled" @click="apply">
            用同款描述 <ArrowUpRight :size="17"/>
          </button>
          <p class="hint">仅填入风格描述，不会提交生成任务。</p>
        </div>
      </div>
    </Dialog>
  </Teleport>
</template>

<style scoped>
.show-sample { display:flex; gap:6px; align-items:center; margin-left:auto; min-height:36px; padding:0; font-size:13px; color:var(--accent) }
.show-sample svg { transition:transform .3s var(--spring) }
.show-sample:hover svg { transform:scale(1.16) }
.example { display:grid; grid-template-columns:1.18fr 1fr; align-items:center; gap:clamp(20px,3vw,36px) }
.print { isolation:isolate; position:relative; width:min(100%,41svh); aspect-ratio:2/3; border-radius:16px; overflow:hidden; user-select:none; justify-self:center }
.print img { position:absolute; inset:0; width:100%; height:100%; max-height:none; object-fit:cover }
.before { clip-path:inset(0 calc(100% - var(--split)) 0 0) }
.line { position:absolute; left:var(--split); top:0; height:100%; width:2px; background:white; transform:translateX(-50%); box-shadow:0 0 6px #03132850 }
.line svg { position:absolute; top:59%; left:50%; transform:translate(-50%,-50%); border:1px solid #fffc; padding:5px; border-radius:50%; background:#23324785; backdrop-filter:blur(12px) }
.print input { position:absolute; inset:0; margin:0; width:100%; height:100%; padding:0; cursor:ew-resize; opacity:0; touch-action:pan-y }
.print:focus-within { outline:2px solid var(--accent); outline-offset:3px }
.print span { position:absolute; pointer-events:none; left:12px; bottom:14px; padding:5px 10px; border-radius:50px; background:#0b12278f; font-size:12px }
.print span:last-child { left:auto; right:12px }
.caption small { font-size:13px; color:var(--accent) }
.caption h3 { font-weight:550; font-size:26px; margin:12px 0 }
.caption p { margin:0 0 24px; font-size:15px; line-height:1.8; color:#d7e5f5 }
.caption .hint { margin:12px 0 0; font-size:12px; color:var(--muted) }
@media(max-width:620px) {
  .example { grid-template-columns:1fr; gap:16px }
  .print { width:min(100%,35svh); aspect-ratio:4/5 }
  .print img { object-position:50% 30% }
  .caption { width:100%; text-align:center }
  .caption h3 { font-size:20px; margin:5px 0 12px }
  .caption .prompt { display:none }
  .caption .hint { margin-top:8px }
  .caption .button { width:100% }
}
@media(max-width:370px) { .show-sample { font-size:12px } .show-sample svg { display:none } }
@media(max-width:620px) and (max-height:690px) {
  .print { width:min(100%,32svh) }
  .caption h3 { display:none }
  .caption .button { margin-top:10px }
}
</style>
