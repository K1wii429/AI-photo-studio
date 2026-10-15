<script setup>
import { computed, ref, watch, onMounted, onBeforeUnmount } from 'vue';
import { useRouter } from 'vue-router';
import { Upload, Scissors, SlidersHorizontal, Image, Save, ArrowRight, Check } from 'lucide-vue-next';
import { request, session } from '../../live/api';
import PrivateImage from '../../live/PrivateImage.vue';
import ErrorNotice from '../../live/ErrorNotice.vue';
import MockNotice from '../../live/MockNotice.vue';
import {imageFromPaste, isEditingText} from '../../lib/clipboardImage';

const router = useRouter(), input = ref(null), file = ref(null), source = ref(''), uploaded = ref(null);
const mode = ref('beautify'), busy = ref(false), phase = ref(''), error = ref(''), quality = ref(null), result = ref(null);
const consent = ref(false), compare = ref(true), split = ref(50), title = ref('本地精修照片');
const beautyDefaults = { smooth:4, whiten:0, brightness:0, contrast:0, highlights:0, shadows:0, warmth:0, saturation:0, sharpness:0 };
const beauty = ref({ ...beautyDefaults }), selectedPreset = ref('natural');
const presets = [
  { key:'natural', name:'自然原生', note:'轻磨皮，保留质感', values:{ ...beautyDefaults } },
  { key:'clear', name:'清透日常', note:'提亮暗部与肤色', values:{ ...beautyDefaults, smooth:5, whiten:2, shadows:20, warmth:5, saturation:6 } },
  { key:'studio', name:'影棚质感', note:'稳住高光与细节', values:{ ...beautyDefaults, smooth:3, contrast:10, highlights:-16, shadows:10, sharpness:3 } },
];
const background = ref({ color:'white', tone_match:0.7, shadow:true });
const modes = [
  { key:'beautify', name:'人像精修', icon:SlidersHorizontal, note:'磨皮、肤色与光照' },
  { key:'matting', name:'透明抠图', icon:Scissors, note:'保留主体，透明 PNG' },
  { key:'background', name:'背景替换', icon:Image, note:'纯色与渐变背景' },
];
const sliderGroups = [
  { name:'肌肤', items:[['smooth','保边磨皮',0,10],['whiten','肤色提亮',0,10]] },
  { name:'光影', items:[['brightness','亮度',-100,100],['contrast','对比度',-100,100],['highlights','高光',-100,100],['shadows','阴影',-100,100]] },
  { name:'色彩与细节', items:[['warmth','冷暖',-100,100],['saturation','饱和度',-100,100],['sharpness','锐度',0,10]] },
];
function applyPreset(preset) { beauty.value = { ...preset.values }; selectedPreset.value = preset.key; }
const colors = [['white','白色','#ffffff'],['blue','蓝色','#438fd2'],['red','红色','#ca4149'],['gray','灰色','#8d9197'],['gradient','渐变','linear-gradient(#d7e2f1,#f8fafc)']];
const modeName = computed(() => modes.find(item => item.key === mode.value)?.name);
let alive = true, selection = 0, controller;

function cancel() { controller?.abort(); controller = null; busy.value = false; phase.value = ''; }
function clearPhoto() {
  selection++; cancel(); if (source.value) URL.revokeObjectURL(source.value);
  source.value = ''; file.value = null; uploaded.value = null; result.value = null; quality.value = null;
}
watch(() => session.loggedIn, loggedIn => { if (!loggedIn) { clearPhoto(); consent.value = false; } });
function pasteImage(event) {
  if (!session.loggedIn || busy.value || isEditingText(event.target)) return;
  const pasted = imageFromPaste(event);
  if (!pasted) return;
  event.preventDefault();
  selectFile(pasted);
}
onMounted(() => window.addEventListener('paste', pasteImage));
onBeforeUnmount(() => { window.removeEventListener('paste', pasteImage); alive = false; clearPhoto(); });

async function selectFile(value) {
  if (!value || busy.value) return;
  const current = ++selection; error.value = '';
  try {
    if (!['image/jpeg','image/png','image/webp'].includes(value.type) || value.size > 10485760)
      throw new Error('请选择 10MB 以内的 JPG、PNG 或 WebP。');
    const bitmap = await createImageBitmap(value);
    const valid = bitmap.width >= 128 && bitmap.height >= 128 && Math.max(bitmap.width, bitmap.height) <= 10000 && bitmap.width * bitmap.height <= 24000000;
    bitmap.close();
    if (!valid) throw new Error('图片边长至少 128 像素，最多 10000 像素且不超过 2400 万像素。');
    if (!alive || current !== selection) return;
    if (source.value) URL.revokeObjectURL(source.value);
    file.value = value; source.value = URL.createObjectURL(value); uploaded.value = null; quality.value = null; result.value = null;
  } catch (e) { if (alive && current === selection) error.value = e.message || '照片无法读取'; }
  finally { if (input.value) input.value.value = ''; }
}

async function process() {
  if (busy.value) return;
  if (!session.loggedIn) return router.push('/login');
  error.value = '';
  if (!file.value) { error.value = '请先选择原始照片。'; return; }
  if (!consent.value) { error.value = '请先同意上传并在本地处理照片。'; return; }
  const selectedMode = mode.value, selectedFile = file.value, version = selection;
  const settings = selectedMode === 'beautify' ? { ...beauty.value } : selectedMode === 'background' ? { ...background.value } : {};
  const active = new AbortController(); controller = active; busy.value = true;
  try {
    if (!uploaded.value) {
      phase.value = '上传照片';
      const body = new FormData(); body.append('file', selectedFile); body.append('consent', 'true'); body.append('local_only', 'true');
      const photo = await request('/photos/upload', { method:'POST', body, signal:active.signal });
      if (active.signal.aborted || !alive || version !== selection) return;
      uploaded.value = photo;
    }
    if (!quality.value) {
      phase.value = '检测照片';
      const checked = await request('/ai/check', { method:'POST', body:{ photo_id:uploaded.value.id }, signal:active.signal });
      if (active.signal.aborted || !alive || version !== selection) return;
      quality.value = checked;
    }
    if (!quality.value.passed) throw new Error((quality.value.issues || []).join('；') || '照片未通过质量检测，请重新选择照片。');
    phase.value = modes.find(item => item.key === selectedMode).name + '处理中';
    const endpoint = selectedMode === 'background' ? 'replace-background' : selectedMode;
    const output = await request('/ai/' + endpoint, { method:'POST', body:{ photo_id:uploaded.value.id, ...settings }, signal:active.signal });
    if (active.signal.aborted || !alive || version !== selection) return;
    if (!output.image_path || !Number.isInteger(output.processed_id)) throw new Error('服务未返回可保存的处理结果，请重试。');
    result.value = { ...output, label:modes.find(item => item.key === selectedMode).name };
  } catch (e) { if (alive && !active.signal.aborted && e.name !== 'AbortError') error.value = e.message; }
  finally { if (controller === active) { controller = null; busy.value = false; phase.value = ''; } }
}

async function save() {
  if (busy.value || !result.value || result.value.mock) return;
  if (!session.loggedIn) return router.push('/login');
  const active = new AbortController(), output = result.value;
  controller = active; busy.value = true; phase.value = '保存作品'; error.value = '';
  try {
    const work = await request('/works/local', { method:'POST', body:{ processed_id:output.processed_id, title:title.value.trim() || '本地精修照片' }, signal:active.signal });
    if (alive && !active.signal.aborted) router.push('/editor/' + work.id);
  } catch (e) { if (alive && !active.signal.aborted && e.name !== 'AbortError') error.value = e.message; }
  finally { if (controller === active) { controller = null; busy.value = false; phase.value = ''; } }
}
</script>

<template>
  <main class="page local-tools-page">
    <header class="page-heading"><div><p class="eyebrow">LOCAL PORTRAIT LAB</p><h1>精修，让真实更出彩。</h1><p class="muted">本地抠图、自然美颜与背景替换，从细节完善你的照片。</p></div><RouterLink to="/studio" class="button secondary">返回创作工作台<ArrowRight :size="16" /></RouterLink></header>
    <div class="local-tools-intro"><span class="badge">本地处理</span><p>照片上传至本站服务进行处理，无需授权发送至云端模型。每次操作均基于当前原图。</p></div>
    <ErrorNotice :error="error" />
    <section v-if="!session.loggedIn" class="panel local-login"><h3>登录后，开启你的照片精修。</h3><p class="muted">处理结果仅对本人可见，可保存至我的作品继续编辑。</p><RouterLink to="/login" class="button primary">登录 / 注册<ArrowRight :size="16" /></RouterLink></section>
    <div v-else class="local-tools-layout">
      <section class="panel local-preview-panel">
        <div class="local-panel-heading"><h3>{{ result ? result.label + '效果' : '你的原始照片' }}</h3><button v-if="source" class="button secondary" :disabled="busy" @click="input.click()"><Upload :size="14" />更换照片</button></div>
        <input ref="input" hidden type="file" accept="image/jpeg,image/png,image/webp" aria-label="选择本地处理照片" :disabled="busy" @change="selectFile($event.target.files[0])" />
        <button v-if="!source" class="upload-zone local-upload" @click="input.click()"><Upload :size="34" /><strong>上传或粘贴一张清晰照片</strong><span>Ctrl/⌘+V · JPG / PNG / WebP · 最大 10MB</span></button>
        <div v-else class="local-preview checkerboard">
          <PrivateImage :src="result?.image_path || source" :alt="result ? result.label + '处理结果' : '原始照片'" />
          <div v-if="result && compare" class="local-before" :style="{ clipPath:`inset(0 ${100 - split}% 0 0)` }"><PrivateImage :src="source" alt="原始照片对比" /></div>
          <template v-if="result && compare"><div class="local-compare-line" :style="{ left:split + '%' }" /><span class="local-image-label before">原图</span><span class="local-image-label after">效果</span></template>
        </div>
        <div v-if="result" class="local-compare"><label class="check-line"><input v-model="compare" type="checkbox" />原图对比</label><input v-if="compare" v-model.number="split" aria-label="调整原图与效果对比分界" type="range" min="0" max="100" /></div>
        <p v-if="quality" class="local-quality" :class="{ passed:quality.passed }" role="status"><Check v-if="quality.passed" :size="15" />{{ quality.passed ? '照片质量检测通过' : (quality.issues || []).join('；') || '照片质量检测未通过' }}</p>
        <MockNotice v-if="result?.mock === true">当前结果为服务端 Mock 演示，尚未完成真实处理。</MockNotice>
        <p class="local-preview-note">{{ result ? '当前显示最近一次处理结果；调整参数后，请点击处理更新预览。' : '建议面向镜头，五官无遮挡，使用均匀光线拍摄。' }}也可按 Ctrl/⌘+V 粘贴新图片。</p>
      </section>
      <aside class="local-controls">
        <section class="panel">
          <div class="local-panel-heading"><h3>选择处理方式</h3><span class="eyebrow">01</span></div>
          <div class="local-modes" role="group" aria-label="本地处理方式"><button v-for="item in modes" :key="item.key" :class="{ active:mode === item.key }" :aria-pressed="mode === item.key" :disabled="busy" @click="mode = item.key"><component :is="item.icon" :size="18" /><span>{{ item.name }}<small>{{ item.note }}</small></span><Check v-if="mode === item.key" :size="15" /></button></div>
          <div v-if="mode === 'beautify'" class="local-parameters"><h4>一键风格预设</h4><div class="beauty-presets"><button v-for="preset in presets" :key="preset.key" :class="{active:selectedPreset===preset.key}" :aria-pressed="selectedPreset===preset.key" :disabled="busy" @click="applyPreset(preset)"><strong>{{preset.name}}</strong><small>{{preset.note}}</small></button></div><div v-for="group in sliderGroups" :key="group.name" class="beauty-group"><h4>{{ group.name }}</h4><label v-for="[key,label,min,max] in group.items" :key="key" class="field"><span>{{ label }}<b>{{ beauty[key] > 0 && min < 0 ? '+' : '' }}{{ beauty[key] }}</b></span><input v-model.number="beauty[key]" type="range" :aria-label="label" :min="min" :max="max" step="1" :disabled="busy" @input="selectedPreset='custom'" /></label></div><button class="link-button" :disabled="busy" @click="applyPreset(presets[0])">恢复自然参数</button><p class="local-preview-note">使用保边滤波、亮部/暗部遮罩和色彩调整。每次点击处理后更新预览，保留真实五官与皮肤纹理。</p></div>
          <div v-else-if="mode === 'background'" class="local-parameters"><h4>背景颜色</h4><div class="local-colors"><button v-for="[code,label,color] in colors" :key="code" :class="{ selected:background.color === code }" :aria-pressed="background.color === code" :disabled="busy" @click="background.color = code"><span :style="{ background:color }" />{{ label }}</button></div><label class="field"><span>色调协调<b>{{ Math.round(background.tone_match * 100) }}%</b></span><input v-model.number="background.tone_match" aria-label="色调协调强度" type="range" min="0" max="1" step="0.05" :disabled="busy" /></label><label class="check-line"><input v-model="background.shadow" type="checkbox" :disabled="busy" />保留自然投影</label></div>
          <p v-else class="local-operation-note">去除原始背景，输出透明底 PNG。棋盘格仅用于展示透明区域，保存时保留透明通道。</p>
          <label class="check-line local-consent"><input v-model="consent" type="checkbox" :disabled="busy" />同意上传并在本站本地处理本人照片</label>
          <button class="button primary local-process" :disabled="busy || !file" @click="process"><component :is="modes.find(item => item.key === mode).icon" :size="16" />{{ busy ? phase + '…' : '开始' + modeName }}<ArrowRight :size="16" /></button>
          <p v-if="busy" class="local-preview-note" role="status">正在{{ phase }}，请稍候。</p>
        </section>
        <section v-if="result" class="panel local-save"><div class="local-panel-heading"><h3>留下满意的版本</h3><span class="eyebrow">02</span></div><label class="field">作品名称<input v-model="title" type="text" maxlength="100" :disabled="busy" /></label><button class="button secondary" :disabled="busy || result.mock" @click="save"><Save :size="16" />保存至我的作品</button><p class="local-preview-note">{{ result.mock ? '模拟结果仅供预览，真实处理完成后才能保存作品。' : '保存当前预览结果后，可继续编辑、下载与分享。' }}</p></section>
      </aside>
    </div>
  </main>
</template>

<style scoped>
.local-tools-intro{display:flex;gap:16px;align-items:center;margin:-10px 0 30px}.local-tools-intro p{font-size:12px;color:#c1cabd;line-height:1.8}.local-tools-intro .badge{flex-shrink:0}.local-tools-layout{display:grid;grid-template-columns:minmax(0,1fr) 350px;gap:28px;align-items:start}.local-panel-heading{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:24px}.local-panel-heading h3{font-size:18px;margin:0}.local-panel-heading .button{padding:9px 12px;font-size:11px}.local-preview{position:relative;height:570px;overflow:hidden;border:1px solid #ffffff22;border-radius:12px}.checkerboard{background-color:#242a28;background-image:linear-gradient(45deg,#ffffff08 25%,transparent 25%),linear-gradient(-45deg,#ffffff08 25%,transparent 25%),linear-gradient(45deg,transparent 75%,#ffffff08 75%),linear-gradient(-45deg,transparent 75%,#ffffff08 75%);background-size:24px 24px;background-position:0 0,0 12px,12px -12px,-12px 0}.local-preview :deep(img){display:block;position:absolute;width:100%;height:100%;object-fit:contain}.local-preview :deep(.image-placeholder){position:absolute;inset:0;display:grid;place-items:center;color:#c1cabd;font-size:12px}.local-before{position:absolute;inset:0;background:#202624}.local-compare-line{position:absolute;top:0;bottom:0;width:2px;background:#d7f57a;pointer-events:none}.local-image-label{position:absolute;bottom:16px;padding:5px 10px;border-radius:5px;background:#111b12b0;backdrop-filter:blur(10px);font-size:10px}.local-image-label.before{left:14px}.local-image-label.after{right:14px}.local-compare{display:flex;gap:24px;align-items:center;margin-top:18px}.local-compare input[type=range]{min-width:0;flex:1;accent-color:#d7f57a}.local-compare .check-line{flex-shrink:0}.local-quality{font-size:12px;display:flex;align-items:center;gap:8px;color:#ffc4bb;margin-top:18px}.local-quality.passed{color:#d7f57a}.local-preview-note{font-size:11px;line-height:1.9;color:#b9c3b5;margin:18px 0 0}.local-upload{height:570px}.local-controls{display:flex;flex-direction:column;gap:24px}.local-modes{display:flex;flex-direction:column;gap:10px}.local-modes button{display:flex;align-items:center;text-align:left;gap:13px;width:100%;padding:15px;border:1px solid #ffffff22;border-radius:10px;background:#ffffff04;color:#e6e9df}.local-modes button>span{flex:1;font-size:13px}.local-modes small{display:block;color:#b9c3b5;font-size:10px;margin-top:6px}.local-modes button.active{border-color:#d7f57a;background:#d7f57a0b}.local-modes button.active>svg{color:#d7f57a}.local-parameters{margin:24px 0}.local-parameters .field{margin-bottom:20px}.local-parameters b{font-weight:400;color:#d7f57a}.local-operation-note{font-size:12px;color:#c1cabd;line-height:2;margin:24px 0}.local-parameters h4{font-size:12px;font-weight:400}.beauty-presets{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:7px;margin:14px 0 28px}.beauty-presets button{padding:12px 7px;border:1px solid #ffffff30;border-radius:9px;background:#ffffff07;text-align:left}.beauty-presets button.active{border-color:#d7f57a;background:#d7f57a12}.beauty-presets strong{display:block;font-size:11px;font-weight:500}.beauty-presets small{display:block;margin-top:6px;font-size:9px;line-height:1.5}.beauty-group{border-top:1px solid #ffffff24;padding-top:17px;margin-top:14px}.beauty-group h4{color:#e5eddd;margin:0 0 18px}.local-colors{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:8px;margin:16px 0 28px}.local-colors button{padding:6px 4px 8px;font-size:10px;border:1px solid transparent;border-radius:7px;background:transparent;color:#c1cabd}.local-colors button>span{display:block;height:27px;border-radius:4px;margin-bottom:8px;border:1px solid #ffffff30}.local-colors button.selected{border-color:#d7f57a;color:#d7f57a}.local-consent{font-size:11px;line-height:1.8;margin:24px 0}.local-process{width:100%;justify-content:space-between}.local-save .button{width:100%;justify-content:center}.local-login{padding-block:50px}.local-login .button{margin-top:20px}
@media(max-width:1050px){.local-tools-layout{grid-template-columns:minmax(0,1fr) 320px;gap:20px}.local-preview,.local-upload{height:490px}.local-preview-panel{padding:24px}}
@media(max-width:750px){.local-tools-layout{grid-template-columns:1fr;gap:20px}.local-preview,.local-upload{height:440px}.local-tools-intro{align-items:flex-start;gap:10px;margin-top:0}.local-tools-intro p{margin:0}.local-preview-panel{padding:20px}.local-panel-heading h3{font-size:16px}.local-compare{gap:12px}.local-tools-page .page-heading{align-items:flex-start}.local-tools-page .page-heading .button{font-size:11px}}
@media(max-width:400px){.local-preview,.local-upload{height:360px}.local-upload strong{font-size:14px}.local-preview-panel{padding:16px}}
</style>
