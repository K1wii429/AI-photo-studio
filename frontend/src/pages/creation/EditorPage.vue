<script setup>
import { ref, computed, watch, onBeforeUnmount } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { Undo2, Redo2, Download, Save, ZoomIn, ZoomOut, Share2 } from 'lucide-vue-next';
import { request, session, useRemote, saveDownload } from '../../live/api';
import PhotoCompare from './PhotoCompare.vue';
import ErrorNotice from '../../live/ErrorNotice.vue';
import { createHistory } from '../../lib/editHistory';
const defaults = { brightness:1, contrast:1, beauty:0, background:'original', crop_left:0, crop_top:0, crop_right:0, crop_bottom:0 };
const sliders = [['brightness','亮度',.5,1.5,.01],['contrast','对比度',.5,1.5,.01],['beauty','美颜',0,1,.01],['crop_left','左侧裁剪',0,.45,.01],['crop_top','顶部裁剪',0,.45,.01],['crop_right','右侧裁剪',0,.45,.01],['crop_bottom','底部裁剪',0,.45,.01]];
const route = useRoute(), router = useRouter(), remote = useRemote(() => session.loggedIn && route.params.id ? '/works/' + route.params.id : null);
const work = computed(() => remote.data), params = ref({ ...defaults }), preview = ref(''), beforePreview = ref(''), zoom = ref(100), error = ref(''), busy = ref(false), rendering = ref(false), dirty = ref(false);
let history = createHistory(defaults), alive = true;
const historyRevision = ref(0), canUndo = computed(() => { historyRevision.value; return history.canUndo; }), canRedo = computed(() => { historyRevision.value; return history.canRedo; });
const actions = new Set();
// Keep the last rendered pair while adjusting sliders, but never across works or users.
function clearPreview() {
  for (const url of [preview, beforePreview]) {
    if (url.value) URL.revokeObjectURL(url.value);
    url.value = '';
  }
}
watch(work, value => {
  clearPreview();
  if (!value) return;
  const initial = { ...defaults, ...value.edit_params };
  history = createHistory(initial);
  historyRevision.value++;
  params.value = initial;
  dirty.value = false;
});
watch([work, () => route.params.id, params], ([currentWork, id, settings], _, onCleanup) => {
  if (!currentWork) { rendering.value = false; return; }
  const controller = new AbortController(), snapshot = { ...settings };
  rendering.value = true;
  const timer = setTimeout(async () => {
    try {
      const crop = Object.fromEntries(Object.entries(snapshot).filter(([key]) => key.startsWith('crop_')));
      const [blob, before] = await Promise.all([
        request('/works/' + id + '/preview', { method:'POST', body:snapshot, signal:controller.signal, blob:true }),
        request('/works/' + id + '/preview', { method:'POST', body:{ ...defaults, ...crop }, signal:controller.signal, blob:true }),
      ]);
      if (controller.signal.aborted) return;
      clearPreview();
      preview.value = URL.createObjectURL(blob);
      beforePreview.value = URL.createObjectURL(before);
      error.value = '';
    } catch (e) {
      if (!controller.signal.aborted && e.name !== 'AbortError') {
        clearPreview();
        error.value = e.message;
      }
    }
    finally { if (!controller.signal.aborted) rendering.value = false; }
  }, 250);
  onCleanup(() => { clearTimeout(timer); controller.abort(); });
}, { immediate:true });
onBeforeUnmount(() => { alive = false; clearPreview(); actions.forEach(controller => controller.abort()); });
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
    <header class="page-heading">
      <div>
        <h1>照片精修</h1>
        <p class="muted">{{ work?.title || '照片编辑' }} · 保存为独立版本</p>
      </div>
      <div class="row-actions">
        <RouterLink to="/tools" class="button secondary">本地照片工具</RouterLink>
        <RouterLink to="/works" class="button secondary">返回作品</RouterLink>
        <button v-if="work" class="button primary" :disabled="busy || rendering || !preview" @click="save">
          <Save :size="16" />{{ busy ? '保存中…' : '保存新版本' }}
        </button>
      </div>
    </header>
    <ErrorNotice :error="remote.error || error" />
    <RouterLink v-if="session.ready && !session.loggedIn" class="button primary"
      :to="{path: '/login', query: {next:route.fullPath}}">登录后继续精修</RouterLink>
    <div v-else-if="work" class="editor-layout">
      <section class="canvas-panel panel" aria-label="精修预览">
        <div class="canvas-tools">
          <button class="icon-button" aria-label="撤销" :disabled="!canUndo || busy" @click="move('undo')"><Undo2 :size="17" /></button>
          <button class="icon-button" aria-label="重做" :disabled="!canRedo || busy" @click="move('redo')"><Redo2 :size="17" /></button>
          <button class="link-button" :disabled="busy" @click="commit({ ...defaults })">恢复原始参数</button>
          <div class="zoom-controls">
            <button class="icon-button" aria-label="缩小" :disabled="zoom <= 50" @click="zoom -= 10"><ZoomOut :size="16" /></button>
            {{ zoom }}%
            <button class="icon-button" aria-label="放大" :disabled="zoom >= 200" @click="zoom += 10"><ZoomIn :size="16" /></button>
          </div>
        </div>
        <PhotoCompare :preview="preview" :before="beforePreview" :source="work.image_path"
          :zoom="zoom" :rendering="rendering" :dirty="dirty" />
      </section>
      <aside class="panel controls"><h3>画面调整</h3>
        <label v-for="[key,title,min,max,step] in sliders" :key="key" class="field"><span>{{ title }}<b>{{ Math.round(params[key] * 100) }}%</b></span><input :aria-label="title" type="range" :min="min" :max="max" :step="step" :value="params[key]" :disabled="busy" @input="commit({ ...params,[key]:Number($event.target.value) })" /></label>
        <label class="field">背景替换<select :value="params.background" :disabled="busy" @change="commit({ ...params,background:$event.target.value })"><option value="original">原始背景</option><option value="white">白色</option><option value="blue">蓝色</option><option value="red">红色</option></select></label>
        <p class="notice">预览与保存由服务端处理。修改后请先保存，再下载新版本。</p><div class="divider" />
        <button class="button primary" :disabled="dirty || busy" @click="download('hd')"><Download :size="16" />下载高清作品</button><button v-if="work.category === 'idphoto'" class="button secondary" :disabled="dirty || busy" @click="download('sheet')">下载 6 寸证件照排版</button><button class="button secondary" :disabled="dirty || busy" @click="download('share',true)"><Share2 :size="16" />分享 / 下载分享图</button><button class="link-button" :disabled="busy || dirty" @click="order">创建数字作品订单 →</button>
      </aside>
    </div><p v-else-if="!remote.error" class="notice">正在读取作品…</p>
  </main>
</template>

<style scoped>
.editor-page .page-heading { margin-bottom: 24px; flex-wrap: wrap }
.editor-page h1 { font-size: clamp(30px,3vw,40px); margin: 0 0 6px }
.editor-page .page-heading .muted { font-size: 14px; overflow-wrap: anywhere }
.editor-layout .canvas-panel { padding: 0; background: #191c1ee8 }
.canvas-tools { padding: 12px 16px; flex-wrap: wrap }
.zoom-controls, .canvas-tools .link-button, .controls .button, .controls .notice, .controls .field b { font-size: 13px }
.zoom-controls, .controls .field b { font-variant-numeric: tabular-nums }
.controls .field { margin-bottom: 16px; gap: 6px }
.controls input[type=range] { min-height: 24px; margin: 0 }
.controls h3 { margin: 0 0 24px }
@media (min-width: 1000px) and (min-height: 740px) {
  .canvas-panel { position: sticky; top: 106px }
}
@media (max-width:750px) {
  .editor-page .page-heading { gap: 16px; margin-bottom: 16px }
  .canvas-tools { gap: 6px; padding: 10px 12px }
  .canvas-tools .link-button { order: 0; width: auto; margin: 0 }
  .zoom-controls { gap: 5px }
  .row-actions { gap: 8px }
  .row-actions .button { padding-inline: 12px; flex-grow: 1 }
}
@media (max-width:360px) {
  .canvas-tools .link-button { order: 3; width: 100% }
}
</style>
