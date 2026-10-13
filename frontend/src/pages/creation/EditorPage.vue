<script setup>
import { ref, computed, watch, onBeforeUnmount } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { Undo2, Redo2, Download, Save, ZoomIn, ZoomOut, Share2 } from 'lucide-vue-next';
import { request, session, useRemote, saveDownload } from '../../live/api';
import PrivateImage from '../../live/PrivateImage.vue';
import ErrorNotice from '../../live/ErrorNotice.vue';
import { createHistory } from '../../lib/editHistory';
const defaults = { brightness:1, contrast:1, beauty:0, background:'original', crop_left:0, crop_top:0, crop_right:0, crop_bottom:0 };
const sliders = [['brightness','亮度',.5,1.5,.01],['contrast','对比度',.5,1.5,.01],['beauty','美颜',0,1,.01],['crop_left','左侧裁剪',0,.45,.01],['crop_top','顶部裁剪',0,.45,.01],['crop_right','右侧裁剪',0,.45,.01],['crop_bottom','底部裁剪',0,.45,.01]];
const route = useRoute(), router = useRouter(), remote = useRemote(() => session.loggedIn ? '/works/' + route.params.id : null);
const work = computed(() => remote.data), params = ref({ ...defaults }), preview = ref(''), beforePreview = ref(''), compare = ref(false), split = ref(50), zoom = ref(100), error = ref(''), busy = ref(false), rendering = ref(false), dirty = ref(false);
let history = createHistory(defaults), alive = true;
const historyRevision = ref(0), canUndo = computed(() => { historyRevision.value; return history.canUndo; }), canRedo = computed(() => { historyRevision.value; return history.canRedo; });
const actions = new Set();
watch(work, value => { if (value) { const initial = { ...defaults, ...value.edit_params }; history = createHistory(initial); historyRevision.value++; params.value = initial; dirty.value = false; } });
watch([work, () => route.params.id, params], ([currentWork, id, settings], _, onCleanup) => {
  preview.value = ''; beforePreview.value = '';
  if (!currentWork) { rendering.value = false; return; }
  const controller = new AbortController(), snapshot = { ...settings };
  let object = '', beforeObject = '';
  rendering.value = true;
  const timer = setTimeout(async () => {
    try {
      const crop = Object.fromEntries(Object.entries(snapshot).filter(([key]) => key.startsWith('crop_')));
      const [blob, before] = await Promise.all([
        request('/works/' + id + '/preview', { method:'POST', body:snapshot, signal:controller.signal, blob:true }),
        request('/works/' + id + '/preview', { method:'POST', body:{ ...defaults, ...crop }, signal:controller.signal, blob:true }),
      ]);
      if (controller.signal.aborted) return;
      object = URL.createObjectURL(blob); beforeObject = URL.createObjectURL(before);
      preview.value = object; beforePreview.value = beforeObject; error.value = '';
    } catch (e) { if (!controller.signal.aborted && e.name !== 'AbortError') error.value = e.message; }
    finally { if (!controller.signal.aborted) rendering.value = false; }
  }, 250);
  onCleanup(() => { clearTimeout(timer); controller.abort(); if (object) URL.revokeObjectURL(object); if (beforeObject) URL.revokeObjectURL(beforeObject); });
}, { immediate:true });
onBeforeUnmount(() => { alive = false; actions.forEach(controller => controller.abort()); });
function commit(next) { params.value = history.apply(next); historyRevision.value++; dirty.value = true; }
function move(direction) { params.value = history[direction](); historyRevision.value++; dirty.value = true; }
async function action(run) {
  if (busy.value) return;
  const controller = new AbortController(), id = String(route.params.id); actions.add(controller); busy.value = true; error.value = '';
  try { await run(controller.signal, id); }
  catch (e) { if (alive && e.name !== 'AbortError') error.value = e.message; }
  finally { actions.delete(controller); if (alive) busy.value = false; }
}
function save() { const settings = { ...params.value }; return action(async (signal,id) => { const next = await request('/works/' + id + '/edit', { method:'POST', body:settings, signal }); if (alive && String(route.params.id) === id) router.push('/editor/' + next.id); }); }
function order() { return action(async (signal,id) => { const created = await request('/orders', { method:'POST', body:{ work_id:Number(id), amount:0 }, signal }); if (alive && String(route.params.id) === id) router.push('/orders/' + created.id); }); }
function download(variant, share = false) { return action(async (signal,id) => { await saveDownload(id, variant, share,signal); }); }
</script>
<template>
  <main class="page editor-page">
    <header class="page-heading"><div><p class="eyebrow">REFINE YOUR PORTRAIT</p><h1>细节，更合心意。</h1><p class="muted">{{ work?.title || '照片编辑' }} · 保存生成独立版本</p></div><div class="row-actions"><RouterLink to="/tools" class="button secondary">本地照片工具</RouterLink><RouterLink to="/works" class="button secondary">返回作品</RouterLink><button v-if="work" class="button primary" :disabled="busy || rendering || !preview" @click="save"><Save :size="16" />{{ busy ? '保存中…' : '保存新版本' }}</button></div></header>
    <ErrorNotice :error="remote.error || error" />
    <RouterLink v-if="!session.loggedIn" to="/login">请先登录</RouterLink>
    <div v-else-if="work" class="editor-layout">
      <section class="canvas-panel panel">
        <div class="canvas-tools"><button class="icon-button" aria-label="撤销" :disabled="!canUndo || busy" @click="move('undo')"><Undo2 :size="17" /></button><button class="icon-button" aria-label="重做" :disabled="!canRedo || busy" @click="move('redo')"><Redo2 :size="17" /></button><button class="link-button" :disabled="busy" @click="commit({ ...defaults })">恢复原始参数</button><div class="zoom-controls"><button class="icon-button" aria-label="缩小" @click="zoom = Math.max(50,zoom - 10)"><ZoomOut :size="16" /></button>{{ zoom }}%<button class="icon-button" aria-label="放大" @click="zoom = Math.min(200,zoom + 10)"><ZoomIn :size="16" /></button></div></div>
        <div class="canvas-stage"><div class="canvas-holder live-canvas" :style="{ transform:`scale(${zoom / 100})` }"><img v-if="preview" :src="preview" alt="编辑结果预览" /><PrivateImage v-else :src="work.image_path" alt="正在生成预览" /><template v-if="compare"><div class="original-overlay" :style="{ width:'100%', clipPath:`inset(0 ${100 - split}% 0 0)` }"><img v-if="beforePreview" :src="beforePreview" alt="相同裁剪的原始照片对比" /></div><div class="compare-divider" :style="{ left:split + '%' }" /></template></div></div>
        <div class="compare-controls"><label class="check-line"><input v-model="compare" type="checkbox" />左右对比</label><input v-if="compare" v-model.number="split" type="range" aria-label="前后对比分界位置" min="0" max="100" /><span class="image-meta" role="status">{{ rendering ? '预览更新中…' : dirty ? '修改尚未保存' : '已保存版本' }}</span></div>
      </section>
      <aside class="panel controls"><h3>掌握每一处细节。</h3>
        <label v-for="[key,title,min,max,step] in sliders" :key="key" class="field"><span>{{ title }}<b>{{ Math.round(params[key] * 100) }}%</b></span><input :aria-label="title" type="range" :min="min" :max="max" :step="step" :value="params[key]" :disabled="busy" @input="commit({ ...params,[key]:Number($event.target.value) })" /></label>
        <label class="field">背景替换<select :value="params.background" :disabled="busy" @change="commit({ ...params,background:$event.target.value })"><option value="original">原始背景</option><option value="white">白色</option><option value="blue">蓝色</option><option value="red">红色</option></select></label>
        <p class="notice">预览和保存均由服务端处理。下载当前已保存版本；修改后请先保存。</p><div class="divider" />
        <button class="button primary" :disabled="dirty || busy" @click="download('hd')"><Download :size="16" />下载高清作品</button><button v-if="work.category === 'idphoto'" class="button secondary" :disabled="dirty || busy" @click="download('sheet')">下载 6 寸证件照排版</button><button class="button secondary" :disabled="dirty || busy" @click="download('share',true)"><Share2 :size="16" />分享 / 下载分享图</button><button class="link-button" :disabled="busy || dirty" @click="order">创建数字作品订单 →</button>
      </aside>
    </div><p v-else class="notice">正在读取作品…</p>
  </main>
</template>
