<script setup>
import { ref, computed } from 'vue'
import { ArrowUpRight, Columns2, Search, X, Check } from 'lucide-vue-next'
import { useRemote } from '../../live/api'
import { categoryNames, labelCategory } from './shared'
import RemoteState from './RemoteState.vue'
import Dialog from './Dialog.vue'
import { selectGalleryStyles, styleDestination } from '../../lib/styleCatalog'
import { looks, createWith } from '../../lib/looks'

const remote = useRemote('/templates')
const category = ref(''), search = ref(''), preview = ref([]), expanded = ref(false), pinned = ref(null)
const presets = looks.map(item => ({
  ...item, to:createWith(item), kind:'文字预设', position:item.position+' 26%'
}))
const categories = computed(() => [
  ['', '全部'], ...Object.entries(categoryNames).filter(([id]) =>
    id === 'idphoto' || presets.some(p => p.category === id) || remote.data?.some(t => t.category === id))
])
const scoped = computed(() => (remote.data || []).filter(t => !category.value || t.category === category.value))
const templates = computed(() => {
  const all = selectGalleryStyles(scoped.value, category.value, search.value);
  const shown = expanded.value || search.value.trim() ? all : all.slice(0, 12);
  return shown.map(t => ({
    id: 'template-' + t.id, name: t.name, image: t.image_path, category: t.category, kind: '参考模板',
    to: styleDestination(t), position: '50% 28%'
  }));
})
const items = computed(() => {
  const text = search.value.trim()
  const local = presets.filter(p => (!category.value || p.category === category.value) &&
    [p.name,p.prompt,labelCategory(p.category)].some(field => field.includes(text)))
  return [...templates.value, ...local]
})
function compare(item) {
  if (!pinned.value) pinned.value = item
  else if (pinned.value.id === item.id) pinned.value = null
  else preview.value = [pinned.value,item]
}
</script>
<template>
  <main class="page catalogue">
    <header class="page-heading">
      <div><p class="eyebrow">STYLE COLLECTION</p><h1>风格探索</h1>
        <p class="muted">点击样片看细节，或选两张并排对比。</p>
      </div>
      <label class="search-box">
        <Search :size="18"/><input v-model="search" type="search" placeholder="搜索风格、光线或场景" aria-label="搜索风格">
      </label>
    </header>
    <div class="segmented">
      <button v-for="[code, name] in categories" :key="code" :class="{active: category === code}"
        :aria-pressed="category === code" @click="category=code; expanded=false">{{ name }}</button>
    </div>
    <RemoteState :remote="remote"/>
    <div v-if="category==='idphoto' && !templates.length && !search.trim()" class="empty-state">
      <h2>制作证件照</h2><p>无需模板，上传照片后选择尺寸和底色。</p>
      <RouterLink view-transition class="button primary" to="/studio?category=idphoto">选择证件照规格<ArrowUpRight :size="18"/></RouterLink>
    </div>
    <div v-else-if="!items.length && !remote.loading" class="empty-state">
      <h2>还没有匹配的风格</h2>
      <button class="button secondary" @click="search=''; category=''">清除筛选</button>
    </div>
    <div class="proofs">
      <article v-for="(item,i) in items" :key="item.id" :style="{animationDelay:Math.min(i,7)*35+'ms'}">
        <button class="sample" :aria-label="'预览'+item.name" @click="preview=[item]">
          <img v-if="item.image" :src="item.image" :style="{objectPosition:item.position}" loading="lazy" alt="">
          <span v-else>暂无风格预览</span>
        </button>
        <button class="lens pin" :aria-label="'对比'+item.name" :aria-pressed="pinned?.id===item.id"
          :title="pinned?.id===item.id?'取消对比':'加入对比'" @click="compare(item)">
          <Check v-if="pinned?.id===item.id" :size="18"/><Columns2 v-else :size="18"/>
        </button>
        <div class="legend">
          <div><small>{{labelCategory(item.category)}} · {{item.kind}}</small><h2>{{item.name}}</h2></div>
          <RouterLink view-transition class="lens" :to="item.to" :aria-label="'使用风格 '+item.name" title="使用风格">
            <ArrowUpRight :size="20"/>
          </RouterLink>
        </div>
      </article>
    </div>
    <button v-if="!search.trim() && (scoped.length > templates.length || expanded)" class="button secondary style-expand"
      @click="expanded=!expanded">{{ expanded ? '收起历史参考素材' : '查看更多参考素材（'+(scoped.length-templates.length)+'）' }}</button>
    <Transition name="pin-bar">
      <div v-if="pinned && !preview.length" class="lens pinned">
        <img v-if="pinned.image" :src="pinned.image" :style="{objectPosition:pinned.position}" alt="">
        <span role="status">已选「{{pinned.name}}」，再选一张对比</span>
        <button aria-label="取消对比" @click="pinned=null"><X :size="18"/></button>
      </div>
    </Transition>
    <Dialog v-if="preview.length" :title="preview.length===1?preview[0].name:'对比风格'" @close="preview=[]">
      <div class="proof-view" :class="{pair:preview.length===2}">
        <article v-for="item in preview" :key="item.id">
          <img v-if="item.image" :src="item.image" :alt="item.name" :style="{objectPosition:item.position}">
          <div v-else class="live-image-placeholder">暂无风格预览</div>
          <div>
            <h3>{{item.name}}</h3><small>{{labelCategory(item.category)}} · {{item.kind}}</small>
            <p>{{item.prompt || '参考图用于服装、环境和构图。'}}</p>
            <RouterLink view-transition class="button primary" :to="item.to">用此风格<ArrowUpRight :size="16"/></RouterLink>
          </div>
        </article>
      </div>
    </Dialog>
  </main>
</template>
<style scoped>
.search-box { position:relative; width:min(100%,310px) }
.search-box svg { position:absolute; left:17px; top:50%; transform:translateY(-50%); z-index:1; color:var(--muted) }
.search-box input { padding:13px 12px 13px 46px; border-radius:28px; background:#ffffff0c }
.segmented { margin-bottom:32px }
.proofs { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:34px 22px }
.proofs article { position:relative; min-width:0; animation:rise .5s var(--ease) backwards }
.sample { position:relative; display:block; width:100%; padding:0; border-radius:20px; overflow:hidden; background:#ffffff09; aspect-ratio:.84 }
.sample img { width:100%; height:100%; transition:transform .65s var(--ease) }
.sample:hover img { transform:scale(1.05) }
.legend { display:flex; align-items:center; gap:10px; justify-content:space-between; padding:16px 2px 0; overflow-wrap:anywhere }
.legend h2 { font-size:21px; margin:5px 0 0; font-weight:550 }
small { font-size:13px }
.pin,.legend a,.pinned button { display:grid; place-items:center; width:42px; height:42px; flex:none }
.pin { position:absolute; top:14px; right:14px; background-color:#11203488 }
.pin[aria-pressed=true] { background:#eff8ff; color:#131f2f }
.pinned { position:sticky; bottom:24px; margin:24px auto 0; width:fit-content; padding:6px 7px; display:flex; gap:12px; align-items:center; background-color:#0d1a2cea; font-size:14px; max-width:100%; z-index:3; overflow-wrap:anywhere }
.pinned img { width:44px; height:44px; border-radius:50% }
.pin-bar-enter-from,.pin-bar-leave-to { opacity:0; transform:translateY(15px) scale(.96) }
.pin-bar-enter-active,.pin-bar-leave-active { transition:transform .3s var(--ease),opacity .28s }
.proof-view article { display:grid; grid-template-columns:1.2fr 1fr; align-items:center; gap:28px; overflow-wrap:anywhere }
.proof-view img { width:100%; aspect-ratio:.8; max-height:54vh; border-radius:16px }
.proof-view h3 { margin-bottom:6px; font-size:22px }
.proof-view p { font-size:14px; color:#d2dce8; margin:15px 0 25px }
.pair { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:18px }
.pair article { display:flex; flex-direction:column; align-items:stretch; gap:16px }
.pair article>div { flex:1; display:flex; flex-direction:column; align-items:flex-start }
.pair .button { margin-top:auto }
@media(max-width:1100px) { .proofs { grid-template-columns:repeat(3,minmax(0,1fr)) } }
@media(max-width:760px) {
 .proofs { grid-template-columns:repeat(2,minmax(0,1fr)); gap:24px 14px }
 .legend { padding:10px 0 0; gap:4px }
 .legend h2 { font-size:16px; margin-top:3px }
 .legend a { width:32px; height:32px }
 .sample { border-radius:15px; aspect-ratio:.76 }
 small { font-size:12px }
 .legend small { display:none }
 .pin { width:36px; height:36px; top:8px; right:8px }
 .proof-view article { grid-template-columns:1fr; gap:16px }
 .proof-view h3 { font-size:17px }
 .proof-view img { max-height:35vh }
 .proof-view p { font-size:13px; margin:8px 0 14px }
 .pair { gap:10px }
 .pair .button { padding:9px; gap:4px }
 .pinned { font-size:13px; gap:4px }
}
</style>
