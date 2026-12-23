<script setup>
import { computed, ref, watch, onMounted, onBeforeUnmount } from 'vue';
import { useRouter } from 'vue-router';
import {
  Upload, Scissors, SlidersHorizontal, Image, Save, ArrowRight, Check,
  Sparkles, Compass, Palette, Crosshair, RotateCcw,
} from 'lucide-vue-next';
import { request, session, useRemote } from '../../live/api';
import PrivateImage from '../../live/PrivateImage.vue';
import ErrorNotice from '../../live/ErrorNotice.vue';
import MockNotice from '../../live/MockNotice.vue';
import { imageFromPaste, isEditingText } from '../../lib/clipboardImage';

const router = useRouter(), input = ref(null), bgInput = ref(null);
const file = ref(null), source = ref(''), uploaded = ref(null);
const customBgFile = ref(null), customBgPreview = ref('');
const mode = ref('beautify'), busy = ref(false), phase = ref(''), error = ref(''), quality = ref(null), result = ref(null);
const consent = ref(false), compare = ref(true), split = ref(50), title = ref('本地精修照片');
const bgTemplates = useRemote('/templates?category=background');

// F11/F13/F41 人像精修九参数
const beautyDefaults = { smooth:4, whiten:0, brightness:0, contrast:0, highlights:0, shadows:0, warmth:0, saturation:0, sharpness:0 };
const beauty = ref({ ...beautyDefaults }), selectedPreset = ref('natural');
const presets = [
  { key:'natural', name:'自然原生', note:'轻磨皮，保留质感', values:{ ...beautyDefaults } },
  { key:'clear', name:'清透日常', note:'提亮暗部与肤色', values:{ ...beautyDefaults, smooth:5, whiten:2, shadows:20, warmth:5, saturation:6 } },
  { key:'studio', name:'影棚质感', note:'稳住高光与细节', values:{ ...beautyDefaults, smooth:3, contrast:10, highlights:-16, shadows:10, sharpness:3 } },
];

// F12 五官精修参数
const retouchDefaults = { eye_enlarge:20, face_slim:15, nose_refine:10, eye_brighten:25, lip_enhance:20 };
const retouch = ref({ ...retouchDefaults });
const retouchSliders = [
  ['eye_enlarge', '自然大眼', 0, 100],
  ['face_slim', '下颌瘦脸', 0, 100],
  ['nose_refine', '鼻翼收敛', 0, 100],
  ['eye_brighten', '眼周提神', 0, 100],
  ['lip_enhance', '自然润唇', 0, 100],
];

// F44 局部修瑕点位
const healSpots = ref([]);
const healRadius = ref(0.02);

// F16 姿态扶正
const pose = ref({ auto_level:true, center_face:true, use_override:false, angle_override:0 });

// F21 本地风格迁移
const styleOpts = ref({ style:'film_warm', intensity:0.75 });
const stylePresets = [
  { key:'film_warm', name:'复古胶片暖调', note:'琥珀暖光与胶片层次' },
  { key:'studio_bw', name:'黑白影棚肖像', note:'高反差经典影棚黑白' },
  { key:'oil_paint', name:'古典油画质感', note:'柔和笔触与厚重色彩' },
  { key:'watercolor', name:'清透水彩插画', note:'淡彩线条与通透观感' },
  { key:'new_chinese', name:'新中式雅韵', note:'低饱和暖宣纸暗角' },
  { key:'cyber_neon', name:'赛博霓虹光影', note:'冷青洋红双色氛围' },
];

// F09/F10/F14 抠图与换底（含发丝精修与自定义背景）
const mattingOpts = ref({ hair_refine:true });
const background = ref({ color:'white', template_id:0, tone_match:0.7, shadow:true, hair_refine:true });

const modes = [
  { key:'beautify', name:'人像精修', icon:SlidersHorizontal, note:'三预设与九项肌肤光影调节' },
  { key:'retouch', name:'五官精修', icon:Sparkles, note:'478 点大眼、瘦脸与润唇' },
  { key:'heal', name:'局部修瑕', icon:Crosshair, note:'点击画面祛痘，不改五官' },
  { key:'pose', name:'姿态扶正', icon:Compass, note:'自动头部水平纠偏与居中' },
  { key:'style', name:'风格迁移', icon:Palette, note:'六款保身份艺术风格滤镜' },
  { key:'matting', name:'透明抠图', icon:Scissors, note:'透明底 PNG 与发丝去溢色' },
  { key:'background', name:'背景替换', icon:Image, note:'纯色、模板或自定义背景图' },
];
const sliderGroups = [
  { name:'肌肤', items:[['smooth','保边磨皮',0,10],['whiten','肤色提亮',0,10]] },
  { name:'光影', items:[['brightness','亮度',-100,100],['contrast','对比度',-100,100],['highlights','高光',-100,100],['shadows','阴影',-100,100]] },
  { name:'色彩与细节', items:[['warmth','冷暖',-100,100],['saturation','饱和度',-100,100],['sharpness','锐度',0,10]] },
];
function applyPreset(preset) { beauty.value = { ...preset.values }; selectedPreset.value = preset.key; }
const colors = [['white','白色','#ffffff'],['blue','蓝色','#438fd2'],['red','红色','#ca4149'],['gray','灰色','#8d9197'],['gradient','渐变','linear-gradient(#d7e2f1,#f8fafc)']];
const modeName = computed(() => modes.find(item => item.key === mode.value)?.name || '处理');
let alive = true, selection = 0, controller;

function cancel() { controller?.abort(); controller = null; busy.value = false; phase.value = ''; }
function clearCustomBg() {
  if (customBgPreview.value) URL.revokeObjectURL(customBgPreview.value);
  customBgPreview.value = '';
  customBgFile.value = null;
  if (bgInput.value) bgInput.value.value = '';
}
function clearPhoto() {
  selection++; cancel();
  if (source.value) URL.revokeObjectURL(source.value);
  source.value = ''; file.value = null; uploaded.value = null; result.value = null; quality.value = null;
  healSpots.value = [];
}
watch(() => session.loggedIn, loggedIn => { if (!loggedIn) { clearPhoto(); clearCustomBg(); consent.value = false; } });
function pasteImage(event) {
  if (!session.loggedIn || busy.value || isEditingText(event.target)) return;
  const pasted = imageFromPaste(event);
  if (!pasted) return;
  event.preventDefault();
  selectFile(pasted);
}
onMounted(() => window.addEventListener('paste', pasteImage));
onBeforeUnmount(() => { window.removeEventListener('paste', pasteImage); alive = false; clearPhoto(); clearCustomBg(); });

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
    healSpots.value = [];
  } catch (e) { if (alive && current === selection) error.value = e.message || '照片无法读取'; }
  finally { if (input.value) input.value.value = ''; }
}

function selectCustomBg(value) {
  if (!value || busy.value) return;
  error.value = '';
  if (!['image/jpeg','image/png','image/webp'].includes(value.type) || value.size > 10485760) {
    error.value = '自定义背景请选择 10MB 以内的 JPG、PNG 或 WebP 图片。';
    return;
  }
  clearCustomBg();
  background.value.template_id = 0;
  customBgFile.value = value;
  customBgPreview.value = URL.createObjectURL(value);
}

function markSpot(event) {
  if (mode.value !== 'heal' || !source.value || busy.value || result.value) return;
  const img = event.currentTarget.querySelector('img');
  if (!img || !img.naturalWidth || !img.naturalHeight) return;
  const rect = img.getBoundingClientRect();
  // object-fit: contain 的真实内容区域换算为归一化坐标 0..1
  const boxRatio = rect.width / rect.height;
  const imgRatio = img.naturalWidth / img.naturalHeight;
  let drawW = rect.width, drawH = rect.height, offsetX = 0, offsetY = 0;
  if (imgRatio > boxRatio) {
    drawH = rect.width / imgRatio;
    offsetY = (rect.height - drawH) / 2;
  } else {
    drawW = rect.height * imgRatio;
    offsetX = (rect.width - drawW) / 2;
  }
  const x = (event.clientX - rect.left - offsetX) / drawW;
  const y = (event.clientY - rect.top - offsetY) / drawH;
  if (x < 0 || x > 1 || y < 0 || y > 1) return;
  if (healSpots.value.length >= 30) { error.value = '单次最多标记 30 个局部修瑕点。'; return; }
  healSpots.value = [...healSpots.value, { x: Number(x.toFixed(4)), y: Number(y.toFixed(4)), radius: healRadius.value }];
}

async function process() {
  if (busy.value) return;
  if (!session.loggedIn) return router.push('/login');
  error.value = '';
  if (!file.value) { error.value = '请先选择原始照片。'; return; }
  if (!consent.value) { error.value = '请先同意上传并在本地处理照片。'; return; }
  if (mode.value === 'heal' && !healSpots.value.length) { error.value = '请先在左侧照片上点击标记需要修瑕的位置。'; return; }

  const selectedMode = mode.value, selectedFile = file.value, version = selection;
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
    if (!quality.value.passed && ['beautify','retouch','pose','matting','background'].includes(selectedMode)) {
      throw new Error((quality.value.issues || []).join('；') || '照片未通过质量检测，请重新选择照片。');
    }

    phase.value = modeName.value + '处理中';
    let output;
    if (selectedMode === 'beautify') {
      output = await request('/ai/beautify', { method:'POST', body:{ photo_id:uploaded.value.id, ...beauty.value }, signal:active.signal });
    } else if (selectedMode === 'retouch') {
      output = await request('/ai/retouch-features', { method:'POST', body:{ photo_id:uploaded.value.id, ...retouch.value }, signal:active.signal });
    } else if (selectedMode === 'heal') {
      output = await request('/ai/blemish-heal', { method:'POST', body:{ photo_id:uploaded.value.id, spots:healSpots.value }, signal:active.signal });
    } else if (selectedMode === 'pose') {
      output = await request('/ai/pose-optimize', {
        method:'POST',
        body:{
          photo_id:uploaded.value.id,
          auto_level:pose.value.auto_level,
          center_face:pose.value.center_face,
          angle_override:pose.value.use_override ? pose.value.angle_override : null,
        },
        signal:active.signal,
      });
    } else if (selectedMode === 'style') {
      output = await request('/ai/style-transfer', { method:'POST', body:{ photo_id:uploaded.value.id, ...styleOpts.value }, signal:active.signal });
    } else if (selectedMode === 'matting') {
      output = await request('/ai/matting', { method:'POST', body:{ photo_id:uploaded.value.id, hair_refine:mattingOpts.value.hair_refine }, signal:active.signal });
    } else if (selectedMode === 'background' && customBgFile.value) {
      const form = new FormData();
      form.append('photo_id', String(uploaded.value.id));
      form.append('background_file', customBgFile.value);
      form.append('tone_match', String(background.value.tone_match));
      form.append('shadow', String(background.value.shadow));
      form.append('hair_refine', String(background.value.hair_refine));
      output = await request('/ai/replace-background-custom', { method:'POST', body:form, signal:active.signal });
    } else {
      const body = {
        photo_id:uploaded.value.id,
        color:background.value.color,
        tone_match:background.value.tone_match,
        shadow:background.value.shadow,
        hair_refine:background.value.hair_refine,
      };
      if (background.value.template_id) body.template_id = background.value.template_id;
      output = await request('/ai/replace-background', { method:'POST', body, signal:active.signal });
    }

    if (active.signal.aborted || !alive || version !== selection) return;
    if (!output.image_path || !Number.isInteger(output.processed_id)) throw new Error('服务未返回可保存的处理结果，请重试。');
    result.value = { ...output, label:modeName.value };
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
    <header class="page-heading">
      <div><p class="eyebrow">LOCAL PORTRAIT LAB</p><h1>精修，让真实更出彩。</h1><p class="muted">人像美颜、五官精修、局部修瑕、姿态扶正、风格迁移、发丝抠图与自定义换底。</p></div>
      <RouterLink to="/studio" class="button secondary">返回创作工作台<ArrowRight :size="16" /></RouterLink>
    </header>
    <div class="local-tools-intro"><span class="badge">本地处理</span><p>照片在本站本地 CPU 管线中处理，无需授权发送至云端模型。每次操作均基于当前原图，可保存至作品继续编辑。</p></div>
    <ErrorNotice :error="error" />
    <section v-if="!session.loggedIn" class="panel local-login"><h3>登录后，开启你的照片精修。</h3><p class="muted">处理结果仅对本人可见，可保存至我的作品继续编辑。</p><RouterLink to="/login" class="button primary">登录 / 注册<ArrowRight :size="16" /></RouterLink></section>
    <div v-else class="local-tools-layout">
      <section class="panel local-preview-panel">
        <div class="local-panel-heading">
          <h3>{{ result ? result.label + '效果' : '你的原始照片' }}</h3>
          <div class="row-actions">
            <button v-if="result && mode === 'heal'" class="button secondary" :disabled="busy" @click="result = null">返回标记修瑕</button>
            <button v-if="source" class="button secondary" :disabled="busy" @click="input.click()"><Upload :size="14" />更换照片</button>
          </div>
        </div>
        <input ref="input" hidden type="file" accept="image/jpeg,image/png,image/webp" aria-label="选择本地处理照片" :disabled="busy" @change="selectFile($event.target.files[0])" />
        <button v-if="!source" class="upload-zone local-upload" @click="input.click()"><Upload :size="34" /><strong>上传或粘贴一张清晰照片</strong><span>Ctrl/⌘+V · JPG / PNG / WebP · 最大 10MB</span></button>
        <div v-else class="local-preview checkerboard" :class="{ 'heal-cursor': mode === 'heal' && !result }" @click="markSpot">
          <PrivateImage :src="result?.image_path || source" :alt="result ? result.label + '处理结果' : '原始照片'" />
          <div v-if="result && compare" class="local-before" :style="{ clipPath:`inset(0 ${100 - split}% 0 0)` }"><PrivateImage :src="source" alt="原始照片对比" /></div>
          <template v-if="result && compare"><div class="local-compare-line" :style="{ left:split + '%' }" /><span class="local-image-label before">原图</span><span class="local-image-label after">效果</span></template>
          <span v-if="mode === 'heal' && !result && healSpots.length" class="heal-count-badge">已标记 {{ healSpots.length }} 处瑕疵</span>
        </div>
        <div v-if="result" class="local-compare"><label class="check-line"><input v-model="compare" type="checkbox" />原图对比</label><input v-if="compare" v-model.number="split" aria-label="调整原图与效果对比分界" type="range" min="0" max="100" /></div>
        <p v-if="result && typeof result.applied_angle === 'number'" class="local-quality passed">已检测到原图倾角 {{ result.roll_before }}°，自动应用纠偏旋转 {{ result.applied_angle }}°。</p>
        <p v-if="quality" class="local-quality" :class="{ passed:quality.passed }" role="status"><Check v-if="quality.passed" :size="15" />{{ quality.passed ? '照片质量检测通过' : (quality.issues || []).join('；') || '照片质量检测未通过' }}</p>
        <MockNotice v-if="result?.mock === true">当前结果为服务端 Mock 演示，尚未完成真实处理。</MockNotice>
        <p class="local-preview-note">{{ mode === 'heal' && !result ? '点击照片上的痘印或斑点进行标记，完成后点击右侧“开始局部修瑕”。' : result ? '当前显示最近一次处理结果；调整参数后，请点击处理更新预览。' : '建议面向镜头，五官无遮挡，使用均匀光线拍摄。' }}也可按 Ctrl/⌘+V 粘贴新图片。</p>
      </section>
      <aside class="local-controls">
        <section class="panel">
          <div class="local-panel-heading"><h3>选择处理方式</h3><span class="eyebrow">01</span></div>
          <div class="local-modes" role="group" aria-label="本地处理方式">
            <button v-for="item in modes" :key="item.key" :class="{ active:mode === item.key }" :aria-pressed="mode === item.key" :disabled="busy" @click="mode = item.key; result = null">
              <component :is="item.icon" :size="18" />
              <span>{{ item.name }}<small>{{ item.note }}</small></span>
              <Check v-if="mode === item.key" :size="15" />
            </button>
          </div>

          <div v-if="mode === 'beautify'" class="local-parameters">
            <h4>一键风格预设</h4>
            <div class="beauty-presets"><button v-for="preset in presets" :key="preset.key" :class="{active:selectedPreset===preset.key}" :aria-pressed="selectedPreset===preset.key" :disabled="busy" @click="applyPreset(preset)"><strong>{{preset.name}}</strong><small>{{preset.note}}</small></button></div>
            <div v-for="group in sliderGroups" :key="group.name" class="beauty-group"><h4>{{ group.name }}</h4><label v-for="[key,label,min,max] in group.items" :key="key" class="field"><span>{{ label }}<b>{{ beauty[key] > 0 && min < 0 ? '+' : '' }}{{ beauty[key] }}</b></span><input v-model.number="beauty[key]" type="range" :aria-label="label" :min="min" :max="max" step="1" :disabled="busy" @input="selectedPreset='custom'" /></label></div>
            <button class="link-button" :disabled="busy" @click="applyPreset(presets[0])">恢复自然参数</button>
          </div>

          <div v-else-if="mode === 'retouch'" class="local-parameters">
            <h4>五官精细调节（基于 478 点人脸定位）</h4>
            <label v-for="[key,label,min,max] in retouchSliders" :key="key" class="field">
              <span>{{ label }}<b>{{ retouch[key] }}</b></span>
              <input v-model.number="retouch[key]" type="range" :aria-label="label" :min="min" :max="max" step="1" :disabled="busy" />
            </label>
            <button class="link-button" :disabled="busy" @click="retouch = { ...retouchDefaults }">恢复温和推荐值</button>
          </div>

          <div v-else-if="mode === 'heal'" class="local-parameters">
            <h4>局部修瑕画笔（F44）</h4>
            <label class="field"><span>修瑕画笔半径<b>{{ Math.round(healRadius * 1000) / 10 }}%</b></span><input v-model.number="healRadius" type="range" min="0.006" max="0.06" step="0.002" :disabled="busy" /></label>
            <div class="row-actions">
              <button class="button secondary" :disabled="busy || !healSpots.length" @click="healSpots = healSpots.slice(0, -1)"><RotateCcw :size="14" />撤销上一点</button>
              <button class="button secondary" :disabled="busy || !healSpots.length" @click="healSpots = []">清空标记 ({{ healSpots.length }})</button>
            </div>
            <p class="local-preview-note">采用 TELEA 纹理修复并羽化融合，仅处理点击圆域，完整保留周围肤质与五官结构。</p>
          </div>

          <div v-else-if="mode === 'pose'" class="local-parameters">
            <h4>姿态水平扶正与构图居中（F16）</h4>
            <label class="check-line"><input v-model="pose.auto_level" type="checkbox" :disabled="busy" />自动检测头部倾角并水平扶正</label>
            <label class="check-line"><input v-model="pose.center_face" type="checkbox" :disabled="busy" />自动水平居中并优化人像重心</label>
            <label class="check-line"><input v-model="pose.use_override" type="checkbox" :disabled="busy" />手动指定旋转微调角度</label>
            <label v-if="pose.use_override" class="field"><span>手动旋转角度<b>{{ pose.angle_override }}°</b></span><input v-model.number="pose.angle_override" type="range" min="-15" max="15" step="0.5" :disabled="busy" /></label>
          </div>

          <div v-else-if="mode === 'style'" class="local-parameters">
            <h4>保身份艺术风格预设（F21）</h4>
            <div class="style-grid">
              <button v-for="item in stylePresets" :key="item.key" :class="{ active: styleOpts.style === item.key }" :disabled="busy" @click="styleOpts.style = item.key">
                <strong>{{ item.name }}</strong>
                <small>{{ item.note }}</small>
              </button>
            </div>
            <label class="field"><span>风格融合强度<b>{{ Math.round(styleOpts.intensity * 100) }}%</b></span><input v-model.number="styleOpts.intensity" type="range" min="0.1" max="1" step="0.05" :disabled="busy" /></label>
          </div>

          <div v-else-if="mode === 'background'" class="local-parameters">
            <h4>背景颜色（纯色 / 渐变）</h4>
            <div class="local-colors"><button v-for="[code,label,color] in colors" :key="code" :class="{ selected:!customBgFile && !background.template_id && background.color === code }" :aria-pressed="!customBgFile && !background.template_id && background.color === code" :disabled="busy" @click="clearCustomBg(); background.template_id = 0; background.color = code"><span :style="{ background:color }" />{{ label }}</button></div>
            <div v-if="(bgTemplates.data || []).length" class="beauty-group">
              <h4>已上架场景背景模板</h4>
              <div class="bg-template-list">
                <button v-for="tpl in bgTemplates.data" :key="tpl.id" :class="{ active: !customBgFile && background.template_id === tpl.id }" :disabled="busy" @click="clearCustomBg(); background.template_id = tpl.id">{{ tpl.name }}</button>
              </div>
            </div>
            <div class="beauty-group">
              <h4>上传自定义背景图（F10）</h4>
              <input ref="bgInput" hidden type="file" accept="image/jpeg,image/png,image/webp" aria-label="上传自定义背景图" :disabled="busy" @change="selectCustomBg($event.target.files[0])" />
              <div class="row-actions">
                <button class="button secondary" :disabled="busy" @click="bgInput.click()"><Upload :size="14" />{{ customBgFile ? '更换自定义背景' : '上传自定义背景图' }}</button>
                <button v-if="customBgFile" class="link-button" :disabled="busy" @click="clearCustomBg">取消自定义图</button>
              </div>
              <div v-if="customBgPreview" class="custom-bg-thumb"><img :src="customBgPreview" alt="自定义背景预览" /><span>{{ customBgFile.name }}</span></div>
            </div>
            <label class="field"><span>色调协调<b>{{ Math.round(background.tone_match * 100) }}%</b></span><input v-model.number="background.tone_match" aria-label="色调协调强度" type="range" min="0" max="1" step="0.05" :disabled="busy" /></label>
            <label class="check-line"><input v-model="background.shadow" type="checkbox" :disabled="busy" />保留自然投影</label>
            <label class="check-line"><input v-model="background.hair_refine" type="checkbox" :disabled="busy" />F14 发丝边缘去溢色精修</label>
          </div>

          <div v-else class="local-parameters">
            <p class="local-operation-note">去除原始背景，输出透明底 PNG。棋盘格仅用于展示透明区域，保存时保留透明通道。</p>
            <label class="check-line"><input v-model="mattingOpts.hair_refine" type="checkbox" :disabled="busy" />F14 开启发丝边缘去溢色与柔和过渡精修</label>
          </div>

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
.local-tools-intro{display:flex;gap:16px;align-items:center;margin:-10px 0 30px}.local-tools-intro p{font-size:12px;color:#c1cabd;line-height:1.8}.local-tools-intro .badge{flex-shrink:0}.local-tools-layout{display:grid;grid-template-columns:minmax(0,1fr) 370px;gap:28px;align-items:start}.local-panel-heading{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:24px}.local-panel-heading h3{font-size:18px;margin:0}.local-panel-heading .button{padding:9px 12px;font-size:11px}.local-preview{position:relative;height:570px;overflow:hidden;border:1px solid #ffffff22;border-radius:12px}.local-preview.heal-cursor{cursor:crosshair}.heal-count-badge{position:absolute;top:14px;left:14px;padding:6px 12px;border-radius:20px;background:#111b12cc;border:1px solid #d7f57a88;color:#d7f57a;font-size:11px;z-index:2}.checkerboard{background-color:#242a28;background-image:linear-gradient(45deg,#ffffff08 25%,transparent 25%),linear-gradient(-45deg,#ffffff08 25%,transparent 25%),linear-gradient(45deg,transparent 75%,#ffffff08 75%),linear-gradient(-45deg,transparent 75%,#ffffff08 75%);background-size:24px 24px;background-position:0 0,0 12px,12px -12px,-12px 0}.local-preview :deep(img){display:block;position:absolute;width:100%;height:100%;object-fit:contain}.local-preview :deep(.image-placeholder){position:absolute;inset:0;display:grid;place-items:center;color:#c1cabd;font-size:12px}.local-before{position:absolute;inset:0;background:#202624}.local-compare-line{position:absolute;top:0;bottom:0;width:2px;background:#d7f57a;pointer-events:none}.local-image-label{position:absolute;bottom:16px;padding:5px 10px;border-radius:5px;background:#111b12b0;backdrop-filter:blur(10px);font-size:10px}.local-image-label.before{left:14px}.local-image-label.after{right:14px}.local-compare{display:flex;gap:24px;align-items:center;margin-top:18px}.local-compare input[type=range]{min-width:0;flex:1;accent-color:#d7f57a}.local-compare .check-line{flex-shrink:0}.local-quality{font-size:12px;display:flex;align-items:center;gap:8px;color:#ffc4bb;margin-top:18px}.local-quality.passed{color:#d7f57a}.local-preview-note{font-size:11px;line-height:1.9;color:#b9c3b5;margin:18px 0 0}.local-upload{height:570px}.local-controls{display:flex;flex-direction:column;gap:24px}.local-modes{display:flex;flex-direction:column;gap:8px}.local-modes button{display:flex;align-items:center;text-align:left;gap:12px;width:100%;padding:12px 14px;border:1px solid #ffffff22;border-radius:10px;background:#ffffff04;color:#e6e9df}.local-modes button>span{flex:1;font-size:13px}.local-modes small{display:block;color:#b9c3b5;font-size:10px;margin-top:4px}.local-modes button.active{border-color:#d7f57a;background:#d7f57a0b}.local-modes button.active>svg{color:#d7f57a}.local-parameters{margin:20px 0}.local-parameters .field{margin-bottom:18px}.local-parameters b{font-weight:400;color:#d7f57a}.local-operation-note{font-size:12px;color:#c1cabd;line-height:2;margin:16px 0}.local-parameters h4{font-size:12px;font-weight:500;margin:0 0 12px}.beauty-presets,.style-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:7px;margin:10px 0 20px}.style-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.beauty-presets button,.style-grid button{padding:10px 8px;border:1px solid #ffffff30;border-radius:9px;background:#ffffff07;text-align:left;color:#eef3ec}.beauty-presets button.active,.style-grid button.active{border-color:#d7f57a;background:#d7f57a12}.beauty-presets strong,.style-grid strong{display:block;font-size:11px;font-weight:500}.beauty-presets small,.style-grid small{display:block;margin-top:5px;font-size:9px;line-height:1.45;color:#b9c3b5}.beauty-group{border-top:1px solid #ffffff24;padding-top:16px;margin-top:14px}.beauty-group h4{color:#e5eddd;margin:0 0 14px}.local-colors{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:8px;margin:12px 0 20px}.local-colors button{padding:6px 4px 8px;font-size:10px;border:1px solid transparent;border-radius:7px;background:transparent;color:#c1cabd}.local-colors button>span{display:block;height:27px;border-radius:4px;margin-bottom:8px;border:1px solid #ffffff30}.local-colors button.selected{border-color:#d7f57a;color:#d7f57a}.bg-template-list{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:12px}.bg-template-list button{padding:7px 12px;border:1px solid #ffffff30;border-radius:8px;background:#ffffff08;font-size:11px;color:#e5eddd}.bg-template-list button.active{border-color:#d7f57a;background:#d7f57a14;color:#d7f57a}.custom-bg-thumb{display:flex;align-items:center;gap:10px;margin-top:12px;padding:8px;border:1px solid #ffffff22;border-radius:8px;background:#ffffff06}.custom-bg-thumb img{width:46px;height:46px;object-fit:cover;border-radius:5px}.custom-bg-thumb span{font-size:11px;color:#c1cabd;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.local-consent{font-size:11px;line-height:1.8;margin:20px 0}.local-process{width:100%;justify-content:space-between}.local-save .button{width:100%;justify-content:center}.local-login{padding-block:50px}.local-login .button{margin-top:20px}
@media(max-width:1050px){.local-tools-layout{grid-template-columns:minmax(0,1fr) 320px;gap:20px}.local-preview,.local-upload{height:490px}.local-preview-panel{padding:24px}}
@media(max-width:750px){.local-tools-layout{grid-template-columns:1fr;gap:20px}.local-preview,.local-upload{height:440px}.local-tools-intro{align-items:flex-start;gap:10px;margin-top:0}.local-tools-intro p{margin:0}.local-preview-panel{padding:20px}.local-panel-heading h3{font-size:16px}.local-compare{gap:12px}.local-tools-page .page-heading{align-items:flex-start}.local-tools-page .page-heading .button{font-size:11px}}
@media(max-width:400px){.local-preview,.local-upload{height:360px}.local-upload strong{font-size:14px}.local-preview-panel{padding:16px}}
</style>
