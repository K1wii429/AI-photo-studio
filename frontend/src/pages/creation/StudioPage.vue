<script setup>
import { ref, watch, nextTick, onBeforeUnmount, computed } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { Upload, Camera, Sparkles, Check, ArrowRight } from 'lucide-vue-next';
import { request, session, useRemote } from '../../live/api';
import PrivateImage from '../../live/PrivateImage.vue';
import ErrorNotice from '../../live/ErrorNotice.vue';
import MockNotice from '../../live/MockNotice.vue';
import {isFeaturedStyle, selectStyles} from '../../lib/styleCatalog';
const query = useRoute(), router = useRouter();
const templates = useRemote('/templates'), routes = useRemote(() => session.loggedIn ? '/tasks/routes' : null);
const categories = [['general','全部'],['idphoto','证件照'],['professional','职业形象'],['portrait','自然写真'],['avatar','头像'],['graduation','毕业纪念']];
const covers = { idphoto:'/images/portrait-reference.png', professional:'/images/professional-reference.png', portrait:'/images/portrait-reference.png', graduation:'/images/graduation-reference.png' };
const file = ref(null), photo = ref(''), template = ref(Number(query.query.template) || 0), category = ref(query.query.category || 'general');
const engine = ref('cloud'), spec = ref('one_inch'), background = ref('white'), count = ref(1), instruction = ref(''), consent = ref(false), busy = ref(false), error = ref(''), quality = ref(''), camera = ref(false), input = ref(null), video = ref(null);
const styling = ref({face:'',hair:'',clothes:'',pose:'',expression:''});
const styleControls = [['face','五官细节',['保持原五官','自然提亮眼周，保留眼形','轻微淡化黑眼圈，保留五官比例']],['hair','发型',['保持原发型','自然短发','自然披肩发','低马尾']],['clothes','服装',['保持原服装','深色商务西装','简洁白衬衫','现代新中式立领服装','黑色学士服']],['pose','姿态',['保持原姿态','自然正面站姿','轻微侧身肖像','放松坐姿']],['expression','表情',['保持原表情','自然微笑','平静自信']]];
let stream, alive = true, selectVersion = 0;
const controller = new AbortController();
const expandedStyles = ref(false);
const scopedTemplates = computed(() => (templates.data || []).filter(t => category.value === 'general' || t.category === category.value));
const visibleTemplates = computed(() => selectStyles(templates.data || [],category.value,expandedStyles.value));
const engineMock = computed(() => category.value !== 'idphoto' && routes.data?.routes?.find(r => r.value === engine.value)?.mock);
watch(() => routes.data, data => { if (data) engine.value = data.default; });
watch(() => templates.data, data => { const selected = data?.find(t => t.id === Number(query.query.template)); if (selected) { category.value = selected.category; expandedStyles.value = !isFeaturedStyle(selected); } });
watch(file, value => { if (photo.value) URL.revokeObjectURL(photo.value); photo.value = value ? URL.createObjectURL(value) : ''; });
function closeCamera() { stream?.getTracks().forEach(t => t.stop()); stream = null; camera.value = false; }
onBeforeUnmount(() => { alive = false; selectVersion++; controller.abort(); closeCamera(); if (photo.value) URL.revokeObjectURL(photo.value); });
async function selectFile(value) {
  const version = ++selectVersion; error.value = ''; quality.value = '';
  if (!value) return;
  if (!['image/jpeg','image/png','image/webp'].includes(value.type) || value.size > 10485760) { error.value = '请选择 10MB 以内的 JPG、PNG 或 WebP。'; return; }
  try {
    const bitmap = await createImageBitmap(value);
    const valid = bitmap.width >= 128 && bitmap.height >= 128 && bitmap.width * bitmap.height <= 24000000 && Math.max(bitmap.width, bitmap.height) <= 10000;
    bitmap.close();
    if (!valid) throw new Error('图片边长至少 128 像素，最多 10000 像素且不超过 2400 万像素。');
    if (alive && version === selectVersion) file.value = value;
  } catch (e) { if (alive && version === selectVersion) error.value = e.message || '照片无法读取'; }
}
async function startCamera() {
  error.value = '';
  try {
    const acquired = await navigator.mediaDevices.getUserMedia({ video:{ facingMode:'user' }, audio:false });
    if (!alive) { acquired.getTracks().forEach(t => t.stop()); return; }
    closeCamera(); stream = acquired; camera.value = true; await nextTick();
    if (!alive || !video.value) { closeCamera(); return; }
    video.value.srcObject = stream; await video.value.play();
  } catch { closeCamera(); if (alive) error.value = '摄像头无法访问，请检查权限或上传照片。'; }
}
function capture() {
  const source = video.value; if (!source?.videoWidth) return;
  const canvas = document.createElement('canvas'); canvas.width = source.videoWidth; canvas.height = source.videoHeight;
  canvas.getContext('2d').drawImage(source, 0, 0);
  canvas.toBlob(blob => { if (alive && blob) { selectFile(new File([blob], 'camera.jpg', { type:'image/jpeg' })); closeCamera(); } }, 'image/jpeg', .95);
}
async function generate() {
  if (busy.value) return;
  error.value = '';
  if (template.value && !templates.data?.some(item => item.id === template.value)) { error.value = '模板尚未加载或已下架，请重新选择风格或刷新模板。'; return; }
  if (!session.loggedIn) return router.push('/login');
  if (!file.value) { error.value = '请先上传照片。'; return; }
  if (!consent.value) { error.value = '请先同意上传和处理照片。'; return; }
  busy.value = true;
  // Snapshot the authorized file and parameters for this task.
  const selected = { category:category.value, spec:category.value === 'idphoto' ? spec.value : null, background:background.value, n:count.value, instruction:[instruction.value,...(category.value === 'idphoto' ? [] : Object.entries(styling.value).filter(([,value]) => value && !value.startsWith('保持')).map(([key,value]) => styleControls.find(item => item[0] === key)[1]+'：'+value))].filter(Boolean).join('；') };
  if (selected.instruction.length > 2000) { error.value = '创作描述与细节设置合计不能超过 2000 字，请缩短描述后重试。'; busy.value = false; return; }
  const selectedRoute = selected.category === 'idphoto' ? 'local' : engine.value, selectedTemplate = template.value;
  try {
    const body = new FormData(); body.append('file', file.value); body.append('consent', 'true');
    const uploaded = await request('/photos/upload', { method:'POST', body, signal:controller.signal });
    const checked = await request('/ai/check', { method:'POST', body:{ photo_id:uploaded.id }, signal:controller.signal });
    quality.value = checked.passed ? '人脸与照片质量检测通过' : (checked.issues || []).join('；');
    if (!checked.passed) throw new Error((checked.issues || []).join('；') || '照片未通过质量检测，请重新上传。');
    const task = await request('/tasks', { method:'POST', body:{ photo_id:uploaded.id, route:selectedRoute, template_id:selectedTemplate || null, params:selected }, signal:controller.signal });
    if (alive) router.push('/tasks/' + task.id);
  } catch (e) { if (alive && e.name !== 'AbortError') error.value = e.message; } finally { if (alive) busy.value = false; }
}
</script>
<template>
  <main class="page creation-page">
    <header class="page-heading"><div><p class="eyebrow">YOUR CREATIVE SPACE</p><h1>让下一张，更像你。</h1><p class="muted">从一张照片开始，探索你的表达。</p></div><div class="studio-actions"><RouterLink to="/tools" class="button secondary">照片精修与换底</RouterLink><RouterLink to="/tasks" class="button secondary">创作任务</RouterLink></div></header>
    <div class="creation-layout">
      <section class="panel upload-panel">
        <div class="creation-title"><span>01</span><h3>你的原始照片</h3></div>
        <div v-if="photo" class="source-preview"><img :src="photo" alt="上传照片预览" /><button class="button secondary" :disabled="busy" @click="input.click()">重新上传</button></div>
        <button v-else class="upload-zone" :disabled="busy" @click="input.click()"><Upload :size="32" /><strong>点击上传照片</strong><span>JPG / PNG / WebP · 最大 10MB</span></button>
        <input ref="input" type="file" hidden accept="image/jpeg,image/png,image/webp" aria-label="上传照片文件" :disabled="busy" @change="selectFile($event.target.files[0])" />
        <div class="upload-buttons"><button class="button secondary" :disabled="busy" @click="startCamera"><Camera :size="16" />打开摄像头</button></div>
        <div class="shoot-guide"><h4>拍摄小提示</h4><p>面向镜头，露出完整五官。<br />选择均匀光线，避免逆光。<br />使用单人清晰照片。</p></div>
        <p v-if="quality" class="notice">{{ quality }}</p>
      </section>
      <section class="configuration">
        <div class="panel">
          <div class="creation-title"><span>02</span><h3>找到适合你的风格</h3></div>
          <div class="segmented"><button v-for="[code,label] in categories" :key="code" :class="{ active:category === code }" @click="category = code; template = 0; expandedStyles = false">{{ label }}</button></div>
          <p class="style-selection-note">先选用途，再选风格。精选中国职场、校园与日常场景，参考图仅迁移服装和环境。</p>
          <ErrorNotice :error="templates.error" />
          <div class="template-options"><button v-for="t in visibleTemplates" :key="t.id" class="template-option" :class="{ selected:template === t.id }" @click="template = t.id; category = t.category"><PrivateImage :src="t.image_path || covers[t.category] || '/images/hero-reference.png'" :alt="t.name" /><span>{{ t.name }}</span><Check v-if="template === t.id" :size="18" /></button></div>
          <button v-if="scopedTemplates.length > visibleTemplates.length || expandedStyles" class="button secondary style-expand" @click="expandedStyles = !expandedStyles">{{ expandedStyles ? '收起历史参考素材' : '查看更多参考素材（'+(scopedTemplates.length-visibleTemplates.length)+'）' }}</button>
          <p v-if="category === 'graduation'" class="muted style-selection-note">学士服素材库保留不同服装与构图供创作参考，精选款优先展示。生成时保持你的五官，不采用参考人物的脸。</p>
          <div v-if="category === 'idphoto'" class="form-grid"><label class="field">尺寸规格<select v-model="spec"><option value="one_inch">一寸 · 25×35mm</option><option value="two_inch">二寸 · 35×49mm</option><option value="small_two_inch">小二寸 · 33×48mm</option></select></label><label class="field">背景颜色<select v-model="background"><option value="white">白色</option><option value="blue">蓝色</option><option value="red">红色</option></select></label></div>
          <label class="field">创作描述<textarea v-model="instruction" maxlength="2000" placeholder="自然的表情、柔和侧光，保留真实五官和年龄特征" /></label>
          <details v-if="category !== 'idphoto'"><summary class="advanced-toggle">细节设置 · 五官 / 发型 / 服装 / 姿态 / 表情</summary><p class="style-selection-note">这些要求会和创作描述一起交给当前生成引擎。默认保留原样，生成效果请以实际结果为准。</p><div class="form-grid"><label v-for="[key,label,options] in styleControls" :key="key" class="field">{{ label }}<select v-model="styling[key]"><option value="">保持原样</option><option v-for="value in options.filter(value => !value.startsWith('保持'))" :key="value" :value="value">{{ value }}</option></select></label></div></details>
        </div>
        <div class="panel engine-panel">
          <div class="creation-title"><span>03</span><h3>把想法，变成作品。</h3></div>
          <div class="form-grid"><label class="field">处理引擎<select :value="category === 'idphoto' ? 'local' : engine" :disabled="category === 'idphoto'" @change="engine = $event.target.value"><option v-for="r in routes.data?.routes || [{value:'cloud'},{value:'local'}]" :key="r.value" :value="r.value">{{ r.value === 'cloud' ? '千问云端' : category === 'idphoto' ? '本地证件照 · 真实处理' : '本地处理' }}{{ r.mock && category !== 'idphoto' ? ' · Mock' : '' }}</option></select></label><label class="field">方案数量<select v-model.number="count"><option v-for="n in [1,2,3,4]" :key="n" :value="n">{{ n }} 个方案</option></select></label></div>
          <MockNotice v-if="engineMock">当前服务端未配置真实生成服务</MockNotice><ErrorNotice :error="routes.error" />
          <label class="check-line"><input v-model="consent" type="checkbox" />同意上传并处理本人照片，云端处理时会发送至模型服务。</label><ErrorNotice :error="error" />
          <button class="button primary generate-button" :disabled="busy || (template > 0 && templates.loading)" @click="generate"><Sparkles :size="17" />{{ busy ? '检测与创建任务中…' : '生成我的照片' }}<ArrowRight :size="17" /></button>
        </div>
      </section>
    </div>
    <div v-if="camera" class="modal-backdrop"><section class="modal" role="dialog" aria-modal="true" aria-label="拍摄照片"><header><h3>拍摄照片</h3><button @click="closeCamera">关闭</button></header><video ref="video" autoplay muted playsinline style="width:100%" /><button class="button primary" @click="capture">拍摄并使用</button></section></div>
  </main>
</template>
