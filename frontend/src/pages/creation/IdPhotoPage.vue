<script setup>
import { ref, computed, onMounted, onBeforeUnmount, watch } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { Upload, Check, ArrowRight, Download, Image as ImageIcon, ScanFace } from 'lucide-vue-next';
import { request, saveDownload, session, useRemote } from '../../live/api';
import PrivateImage from '../../live/PrivateImage.vue';
import ErrorNotice from '../../live/ErrorNotice.vue';
import {imageFromPaste, isEditingText} from '../../lib/clipboardImage';
import {idReferenceSettings} from '../../lib/idPhotoReference';

const router = useRouter(), route = useRoute();
const references = useRemote('/templates?category=idphoto');
const selectedReference = ref(0);
const specs = [
  { key:'one_inch', name:'一寸', size:'25 × 35 mm', pixels:'295 × 413 px' },
  { key:'two_inch', name:'二寸', size:'35 × 49 mm', pixels:'413 × 579 px' },
  { key:'small_two_inch', name:'小二寸', size:'33 × 48 mm', pixels:'390 × 567 px' },
];
const colors = [
  { key:'white', name:'纯白', swatch:'#fff' },
  { key:'blue', name:'标准蓝', swatch:'#438edb' },
  { key:'red', name:'标准红', swatch:'#dc3232' },
];
const outfits = [
  { key:'original', name:'保留原衣', description:'只规范尺寸与底色，不改动服装', image:'' },
  { key:'white_shirt', name:'白衬衫', description:'清爽简洁，适合校园与日常资料', image:'/files/templates/cn-idphoto-studio.webp' },
  { key:'dark_suit', name:'深色正装', description:'稳重利落，适合求职与职业资料', image:'/files/templates/cn-idphoto-white-suit-man.png' },
];
const selectedSpec = ref('one_inch'), selectedColor = ref('white');
const selectedOutfit = ref('original');
const requiresCloud = computed(() => selectedOutfit.value !== 'original');
const cloudRoutes = useRemote(() => session.loggedIn ? '/tasks/routes' : null);
const cloudUnavailable = computed(() => cloudRoutes.data?.routes?.find(route => route.value === 'cloud')?.mock);
const input = ref(null), file = ref(null), preview = ref(''), consent = ref(false), uploadedPhotoId = ref(null);
const task = ref(null), work = ref(null), stage = ref(''), error = ref(''), busy = ref(false);
// F43 用途规则校验与 F45 批量导出
const purposeRules = useRemote('/photos/purpose-rules');
const selectedPurpose = ref('general_one_inch'), purposeReport = ref(null), purposeBusy = ref(false);
const batchSpecs = ref(['one_inch', 'two_inch']), batchColors = ref(['white', 'blue']), batchSheets = ref(['six_inch']);
const batchBusy = ref(false), batchMessage = ref('');
const paperOptions = [['five_inch', '5 寸相纸'], ['six_inch', '6 寸相纸'], ['a4', 'A4 排版']];
const resultPath = computed(() => task.value?.status === 'done' ? task.value.results?.[0] : '');
let activeController, pollTimer, generation = 0, alive = true;

function resetResult() { clearTimeout(pollTimer); task.value = null; work.value = null; }
function chooseOutfit(key) {
  selectedReference.value = 0;
  if (busy.value || selectedOutfit.value === key) return;
  selectedOutfit.value = key;
  consent.value = false;
  resetResult();
}
function chooseReference(reference) {
  if (busy.value) return;
  const settings = idReferenceSettings(reference);
  if (!settings) return;
  chooseOutfit(settings.outfit);
  selectedColor.value = settings.background;
  selectedReference.value = reference.id;
  resetResult();
}
watch([() => references.data, () => route.query.reference], ([items, id]) => {
  const reference = items?.find(item => item.id === Number(id));
  if (reference) chooseReference(reference);
}, {immediate:true});
function selectFile(value) {
  if (!value || busy.value) return;
  error.value = '';
  if (!['image/jpeg','image/png','image/webp'].includes(value.type) || value.size > 10485760) {
    error.value = '请选择 10MB 以内的 JPG、PNG 或 WebP 照片。'; return;
  }
  if (preview.value) URL.revokeObjectURL(preview.value);
  file.value = value; preview.value = URL.createObjectURL(value); uploadedPhotoId.value = null; purposeReport.value = null; batchMessage.value = ''; resetResult();
  if (input.value) input.value.value = '';
}
async function ensureUploadedLocal() {
  if (uploadedPhotoId.value) return uploadedPhotoId.value;
  if (!file.value) throw new Error('请先上传一张正面单人照片。');
  if (!consent.value) throw new Error('请先勾选同意在本站本地处理本人照片。');
  const data = new FormData(); data.append('file', file.value); data.append('consent', 'true'); data.append('local_only', 'true');
  const photo = await request('/photos/upload', { method:'POST', body:data });
  uploadedPhotoId.value = photo.id;
  return photo.id;
}
async function runPurposeCheck() {
  if (purposeBusy.value || busy.value) return;
  if (!session.loggedIn) return router.push('/login');
  purposeBusy.value = true; error.value = ''; purposeReport.value = null;
  try {
    const photoId = await ensureUploadedLocal();
    purposeReport.value = await request('/photos/validate-purpose', { method:'POST', body:{ photo_id:photoId, purpose:selectedPurpose.value } });
  } catch (e) { error.value = e.message; }
  finally { purposeBusy.value = false; }
}
function toggleMulti(listRef, key) {
  const cur = listRef.value;
  listRef.value = cur.includes(key) ? cur.filter(item => item !== key) : [...cur, key];
}
async function runBatchExport() {
  if (batchBusy.value || busy.value) return;
  if (!session.loggedIn) return router.push('/login');
  if (!batchSpecs.value.length || !batchColors.value.length) { error.value = '请至少勾选一个规格和一种底色。'; return; }
  batchBusy.value = true; error.value = ''; batchMessage.value = '';
  try {
    const photoId = await ensureUploadedLocal();
    const blob = await request('/photos/batch-export', {
      method:'POST',
      body:{ photo_id:photoId, specs:batchSpecs.value, backgrounds:batchColors.value, sheets:batchSheets.value, hair_refine:true },
      blob:true,
    });
    const url = URL.createObjectURL(blob), a = document.createElement('a');
    a.href = url; a.download = `AI照相馆-多规格批量导出-${photoId}.zip`; a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    batchMessage.value = '多规格证件照与排版 ZIP 包已开始下载。';
  } catch (e) { error.value = e.message; }
  finally { batchBusy.value = false; }
}
async function poll(taskId, version) {
  try {
    const current = await request('/tasks/' + taskId, { signal:activeController.signal });
    if (!alive || version !== generation) return;
    task.value = current;
    if (['pending','running'].includes(current.status)) pollTimer = setTimeout(() => poll(taskId, version), 1500);
    else { busy.value = false; stage.value = ''; if (current.status === 'failed') error.value = current.error || '证件照处理失败，请换一张照片重试。'; }
  } catch (e) {
    if (alive && version === generation && e.name !== 'AbortError') { error.value = e.message; busy.value = false; stage.value = ''; }
  }
}
async function generate() {
  if (busy.value) return;
  if (!session.loggedIn) return router.push('/login');
  error.value = '';
  if (!file.value) { error.value = '请先上传一张正面单人照片。'; return; }
  if (!consent.value) { error.value = requiresCloud.value ? '请先同意将本人照片发送至千问进行换装。' : '请先同意上传并在本站本地处理照片。'; return; }
  if (requiresCloud.value && cloudUnavailable.value) { error.value = '千问图像编辑服务尚未配置，当前无法真实换装。'; return; }
  activeController?.abort(); resetResult();
  const version = ++generation, controller = new AbortController(); activeController = controller;
  busy.value = true;
  try {
    stage.value = '上传原图';
    const data = new FormData(); data.append('file', file.value); data.append('consent', 'true'); data.append('local_only', requiresCloud.value ? 'false' : 'true');
    const photo = await request('/photos/upload', { method:'POST', body:data, signal:controller.signal });
    stage.value = '检测清晰度与人脸';
    const quality = await request('/ai/check', { method:'POST', body:{ photo_id:photo.id }, signal:controller.signal });
    if (!quality.passed) throw new Error((quality.issues || []).join('；') || '照片未通过质量检测，请更换照片。');
    stage.value = requiresCloud.value ? '千问换装、质检与换底' : '抠图、裁剪与换底';
    const created = await request('/tasks', { method:'POST', body:{ photo_id:photo.id, route:requiresCloud.value ? 'cloud' : 'local', params:{ category:'idphoto', outfit:selectedOutfit.value, spec:selectedSpec.value, background:selectedColor.value, n:1 } }, signal:controller.signal });
    task.value = created;
    await poll(created.id, version);
  } catch (e) {
    if (alive && version === generation && e.name !== 'AbortError') { error.value = e.message; busy.value = false; stage.value = ''; }
  }
}
async function save() {
  if (busy.value || !resultPath.value || task.value?.mock) return;
  busy.value = true; error.value = '';
  try {
    work.value = await request('/works', { method:'POST', body:{ task_id:task.value.id, result_index:0, title:'证件照 · ' + specs.find(item => item.key === selectedSpec.value).name + ' · ' + outfits.find(item => item.key === selectedOutfit.value).name } });
  } catch (e) { error.value = e.message; }
  finally { busy.value = false; }
}
async function download(variant) {
  if (!work.value || busy.value) return;
  busy.value = true; error.value = '';
  try { await saveDownload(work.value.id, variant); }
  catch (e) { error.value = e.message; }
  finally { busy.value = false; }
}
watch(() => session.loggedIn, value => { if (!value) { activeController?.abort(); resetResult(); } });
function pasteImage(event) {
  if (!session.loggedIn || busy.value || isEditingText(event.target)) return;
  const pasted = imageFromPaste(event);
  if (!pasted) return;
  event.preventDefault();
  selectFile(pasted);
}
onMounted(() => window.addEventListener('paste', pasteImage));
onBeforeUnmount(() => { window.removeEventListener('paste', pasteImage); alive = false; generation++; activeController?.abort(); clearTimeout(pollTimer); if (preview.value) URL.revokeObjectURL(preview.value); });
</script>

<template>
  <main class="page id-photo-page">
    <header class="page-heading"><div><h1>一张得体的证件照，<br>从这里开始。</h1><p class="muted">选择服装、规格与底色，制作并下载电子照或六寸排版。</p></div><RouterLink to="/studio" class="button secondary">探索其他风格<ArrowRight :size="16" /></RouterLink></header>
    <div class="id-feature-strip"><span><ScanFace :size="17" />人脸与质量检测</span><span><ImageIcon :size="17" />真实抠图与换底</span><span><Download :size="17" />300 DPI 电子照 / 六寸排版</span></div>
    <ErrorNotice :error="error" />
    <section class="panel id-outfit-panel"><div class="id-heading"><span>01 / 服装参考</span><strong>先决定是否换装，再选择尺寸和底色</strong></div><div class="id-outfit-grid"><button v-for="item in outfits" :key="item.key" class="id-outfit-card" :class="{active:selectedOutfit===item.key}" :aria-pressed="selectedOutfit===item.key" :disabled="busy" @click="chooseOutfit(item.key)"><div class="id-outfit-visual"><img v-if="item.image" :src="item.image" :alt="item.name+'证件照服装参考'" /><div v-else class="id-original-preview"><img v-if="preview" :src="preview" alt="当前上传的原衣照片" /><ImageIcon v-else :size="36" /></div><span v-if="item.key!=='original'" class="id-cloud-badge">千问真实换装</span><span v-else class="id-cloud-badge">本地原衣处理</span></div><div class="id-outfit-copy"><strong>{{ item.name }}</strong><small>{{ item.description }}</small><Check v-if="selectedOutfit===item.key" :size="18" /></div></button></div><p class="id-hint">参考图只用于展示服装，不会替换你的面部。{{ requiresCloud ? '当前选择会把本人照片发送至千问图像编辑，换装后再在本地制作证件照。' : '保留原衣不会调用云端换装。' }}</p><p v-if="requiresCloud && cloudUnavailable" class="id-hint id-warning">千问图像编辑服务暂未配置，真实换装目前无法提交。</p></section>
    <section class="panel id-reference-panel"><div class="id-heading"><span>搭配灵感 / 男女参考</span><strong>选择参考搭配，自动设置服装与底色</strong></div><ErrorNotice :error="references.error" /><div class="id-reference-grid"><button v-for="reference in references.data || []" :key="reference.id" class="id-outfit-card" :class="{active:selectedReference===reference.id}" :aria-pressed="selectedReference===reference.id" :disabled="busy" @click="chooseReference(reference)"><img :src="reference.image_path" :alt="reference.name" loading="lazy" decoding="async" /><span>{{ reference.name }}</span></button></div><p class="id-hint">搭配选择不会上传参考人物的脸作为身份。实际服装取自专用服装参考，你的面部来自你上传的原图；尺寸仍由下方规格决定。</p></section>
    <div v-if="!session.loggedIn" class="panel id-signin"><h2>先登录，再制作证件照。</h2><p>照片与处理结果仅对本人可见。</p><RouterLink class="button primary" to="/login">登录 / 注册<ArrowRight :size="16" /></RouterLink></div>
    <div v-else class="id-layout">
      <section class="panel id-source">
        <div class="id-heading"><span>02 / 原始照片</span><strong>请使用无遮挡的单人正面照片</strong></div>
        <input ref="input" hidden type="file" accept="image/jpeg,image/png,image/webp" aria-label="选择证件照原图" :disabled="busy" @change="selectFile($event.target.files[0])" />
        <button v-if="!preview" class="upload-zone id-upload" :disabled="busy" @click="input.click()"><Upload :size="32" /><strong>上传或粘贴照片</strong><span>Ctrl/⌘+V · JPG / PNG / WebP · 10 MB 以内</span></button>
        <div v-else class="id-source-image"><img :src="preview" alt="证件照原始照片预览" /><button class="button secondary" :disabled="busy" @click="input.click()">更换照片</button></div>
        <p class="id-hint">也可按 Ctrl/⌘+V 粘贴新图片，替换当前原图。尽量露出双耳和肩部，保持自然表情、均匀光线。不同考试或机构的尺寸、底色要求可能不同，请以其正式要求为准。</p>
      </section>
      <section class="id-options">
        <div class="panel"><div class="id-heading"><span>03 / 照片规格</span><strong>选定用途要求的尺寸</strong></div><div class="id-spec-grid"><button v-for="item in specs" :key="item.key" class="id-spec" :class="{active:selectedSpec===item.key}" :aria-pressed="selectedSpec===item.key" :disabled="busy" @click="selectedSpec=item.key;resetResult()"><span class="id-spec-icon"/><strong>{{ item.name }}</strong><small>{{ item.size }}</small><small>{{ item.pixels }}</small><Check v-if="selectedSpec===item.key" :size="16" /></button></div></div>
        <div class="panel"><div class="id-heading"><span>04 / 背景底色</span><strong>白、蓝、红三种常用底色</strong></div><div class="id-color-grid"><button v-for="item in colors" :key="item.key" :class="{active:selectedColor===item.key}" :aria-pressed="selectedColor===item.key" :disabled="busy" @click="selectedColor=item.key;resetResult()"><i :style="{background:item.swatch}" />{{ item.name }}<Check v-if="selectedColor===item.key" :size="16" /></button></div><label class="check-line id-consent"><input v-model="consent" type="checkbox" :disabled="busy" />{{ requiresCloud ? '同意将本人照片发送至千问图像编辑进行换装，并在本站完成证件照制作' : '同意上传并在本站本地处理本人照片' }}</label><button class="button primary id-generate" :disabled="busy || !file || (requiresCloud && cloudUnavailable)" @click="generate">{{ busy ? stage + '…' : requiresCloud ? '千问换装并生成证件照' : '生成证件照' }}<ArrowRight :size="17" /></button><p class="id-hint">{{ requiresCloud ? 'AI 换装会真实改变服装，随后使用本地裁剪、抠图与换底；生成后请核对人物身份及用途要求。' : '原衣流程仅使用本站本地图像处理，不调用云端生成模型。' }}抠图服务不可用时会明确报错，不会把原图冒充证件照。</p></div>
      </section>
      <section class="panel id-result"><div class="id-heading"><span>05 / 成品交付</span><strong>{{ resultPath ? '选择满意的成品' : '处理结果将在这里出现' }}</strong></div><div class="id-result-image" :class="{empty:!resultPath}"><PrivateImage v-if="resultPath" :src="resultPath" alt="生成的标准证件照" /><div v-else><ImageIcon :size="38" /><p>{{ busy ? '正在制作证件照…' : '上传照片并选择服装、规格与底色' }}</p><span v-if="task">任务状态：{{ task.status }} · {{ task.progress }}%</span></div></div><template v-if="resultPath"><p class="id-hint">已生成 {{ outfits.find(item=>item.key===selectedOutfit).name }} · {{ specs.find(item=>item.key===selectedSpec).name }} · {{ colors.find(item=>item.key===selectedColor).name }}底。保存后可下载电子照与六寸排版。</p><button v-if="!work" class="button primary id-result-action" :disabled="busy || task?.mock" @click="save">保存到我的作品<ArrowRight :size="16" /></button><template v-else><div class="id-downloads"><button class="button secondary" :disabled="busy" @click="download('hd')"><Download :size="15" />电子照</button><button class="button secondary" :disabled="busy" @click="download('sheet')"><Download :size="15" />六寸排版</button></div><RouterLink class="button primary id-result-action" :to="'/editor/'+work.id">继续编辑<ArrowRight :size="16" /></RouterLink></template></template><RouterLink v-if="task?.id" class="id-task-link" :to="'/tasks/'+task.id">查看任务详情 →</RouterLink></section>
    </div>
    <section v-if="session.loggedIn" class="id-extra-grid">
      <div class="panel">
        <div class="id-heading"><span>F43 / 用途规则合规校验</span><strong>按考试、公考、签证等用途逐项核查照片</strong></div>
        <div class="row-actions">
          <select v-model="selectedPurpose" aria-label="选择校验用途" :disabled="purposeBusy">
            <option v-for="rule in purposeRules.data || []" :key="rule.code" :value="rule.code">{{ rule.name }}</option>
          </select>
          <button class="button secondary" :disabled="purposeBusy || !file || !consent" @click="runPurposeCheck">{{ purposeBusy ? '正在校验…' : '执行用途校验' }}</button>
        </div>
        <div v-if="purposeReport" class="purpose-report">
          <p class="purpose-summary" :class="{ ok: purposeReport.passed }">{{ purposeReport.passed ? '全部参考项目通过' : '发现待调整项，请查看明细' }} · 来源：{{ purposeReport.rule.source }}</p>
          <ul class="purpose-list">
            <li v-for="item in purposeReport.checks" :key="item.item" :class="{ ok: item.passed }">
              <strong>{{ item.passed ? '通过' : '待改进' }} · {{ item.item }}</strong>
              <span>要求：{{ item.expected }} ｜ 实测：{{ item.actual }}</span>
              <small>{{ item.message }}</small>
            </li>
          </ul>
          <p class="id-hint">{{ purposeReport.disclaimer }}</p>
        </div>
      </div>
      <div class="panel">
        <div class="id-heading"><span>F45 / 批量排版与多规格一键导出</span><strong>单张原图一次抠图，打包多规格电子照与相纸排版 ZIP</strong></div>
        <div class="batch-group">
          <small>导出规格（多选）</small>
          <div class="row-actions">
            <button v-for="item in specs" :key="item.key" class="button secondary" :class="{ 'batch-active': batchSpecs.includes(item.key) }" @click="toggleMulti(batchSpecs, item.key)">{{ item.name }}</button>
          </div>
        </div>
        <div class="batch-group">
          <small>导出底色（多选）</small>
          <div class="row-actions">
            <button v-for="item in colors" :key="item.key" class="button secondary" :class="{ 'batch-active': batchColors.includes(item.key) }" @click="toggleMulti(batchColors, item.key)">{{ item.name }}</button>
          </div>
        </div>
        <div class="batch-group">
          <small>相纸排版（多选）</small>
          <div class="row-actions">
            <button v-for="[code, label] in paperOptions" :key="code" class="button secondary" :class="{ 'batch-active': batchSheets.includes(code) }" @click="toggleMulti(batchSheets, code)">{{ label }}</button>
          </div>
        </div>
        <button class="button primary id-result-action" :disabled="batchBusy || !file || !consent" @click="runBatchExport"><Download :size="16" />{{ batchBusy ? '正在批量抠图与打包 ZIP…' : '一键打包下载多规格 ZIP' }}</button>
        <p v-if="batchMessage" class="id-hint id-batch-ok">{{ batchMessage }}</p>
      </div>
    </section>
  </main>
</template>

<style scoped>
.id-photo-page{max-width:1700px}.id-photo-page .page-heading h1{font-size:clamp(38px,4.2vw,68px);line-height:1.17}.id-feature-strip{display:flex;gap:22px;flex-wrap:wrap;margin:-4px 0 28px;padding:12px 0;border-top:1px solid var(--line);border-bottom:1px solid var(--line)}.id-feature-strip span{display:flex;align-items:center;gap:8px;font-size:13px;color:var(--muted)}.id-feature-strip svg{color:var(--accent)}.id-layout{display:grid;grid-template-columns:minmax(260px,1fr) minmax(360px,1.2fr) minmax(260px,.9fr);align-items:start;gap:20px}.id-options{display:flex;flex-direction:column;gap:20px}.id-heading{display:flex;flex-direction:column;gap:8px;margin-bottom:22px}.id-heading span{font-size:12px;letter-spacing:.08em;color:var(--accent-warm);font-weight:600}.id-heading strong{font-size:18px;font-weight:550}.id-upload{height:420px}.id-source-image{height:420px;position:relative;display:flex;align-items:center;justify-content:center;background:#070d16a8;border-radius:14px;overflow:hidden}.id-source-image img{width:100%;height:100%;object-fit:contain}.id-source-image .button{position:absolute;bottom:16px;left:50%;transform:translateX(-50%);background:rgba(12,20,34,.82);backdrop-filter:blur(16px)}.id-hint{font-size:13px;line-height:1.8;color:var(--muted);margin:18px 0 0}.id-batch-ok{color:var(--accent-warm)}.id-spec-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}.id-spec{position:relative;min-height:150px;display:flex;flex-direction:column;align-items:start;gap:8px;padding:15px;border:1px solid var(--line);border-radius:14px;text-align:left;background:rgba(255,255,255,.03);transition:border-color 180ms var(--ease),background-color 180ms var(--ease)}.id-spec.active,.id-color-grid button.active{border-color:var(--accent-warm);background:var(--accent-warm-soft)}.id-spec-icon{display:block;width:25px;height:34px;border:1px solid rgba(200,228,255,.45);border-radius:2px;margin-bottom:2px}.id-spec strong{font-size:15px;font-weight:550}.id-spec small{font-size:12px;color:var(--muted)}.id-spec svg{position:absolute;right:12px;top:12px;color:var(--accent-warm)}.id-color-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px}.id-color-grid button{display:flex;align-items:center;gap:9px;min-height:55px;padding:8px 10px;border:1px solid var(--line);border-radius:12px;background:rgba(255,255,255,.03);font-size:13px;transition:border-color 180ms var(--ease),background-color 180ms var(--ease)}.id-color-grid i{display:block;width:20px;height:20px;border:1px solid rgba(255,255,255,.48);border-radius:50%}.id-color-grid svg{margin-left:auto;color:var(--accent-warm)}.id-consent{margin:26px 0 19px;font-size:13px}.id-generate,.id-result-action{width:100%;justify-content:space-between}.id-result-image{height:420px;display:flex;align-items:center;justify-content:center;overflow:hidden;background:radial-gradient(circle at 50% 40%,rgba(200,228,255,.1),rgba(8,14,24,.88) 75%);border:1px solid var(--line);border-radius:14px}.id-result-image :deep(img){width:100%;height:100%;object-fit:contain}.id-result-image>div{text-align:center;color:var(--muted);padding:25px;font-size:13px}.id-result-image>div svg{color:var(--accent);margin:auto}.id-result-image>div p{margin:20px 0 5px}.id-result-image>div span{font-size:12px}.id-result-action{margin-top:22px}.id-downloads{display:flex;gap:8px;margin-top:20px}.id-downloads .button{flex:1;padding:12px 10px;font-size:13px}.id-task-link{display:inline-block;margin-top:20px;color:var(--accent);font-size:13px}.id-signin{text-align:center;padding:55px}.id-signin p{color:var(--muted)}.id-signin .button{margin-top:15px}@media(max-width:1250px){.id-layout{grid-template-columns:1fr 1fr}.id-result{grid-column:1/-1}.id-result-image{height:470px}}@media(max-width:760px){.id-layout{grid-template-columns:1fr}.id-result{grid-column:auto}.id-source-image,.id-upload,.id-result-image{height:360px}.id-photo-page .page-heading h1{font-size:38px}.id-feature-strip{gap:12px 16px}.id-spec-grid{gap:7px}.id-spec{padding:10px;min-height:135px}.id-spec small{font-size:11px}}@media(max-width:380px){.id-color-grid{grid-template-columns:1fr}.id-spec strong{font-size:13px}}
</style>

<style scoped>
.id-outfit-panel{margin-bottom:20px}
.id-reference-panel{margin-bottom:20px}
.id-reference-grid{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:12px}
.id-reference-grid img{display:block;width:100%;aspect-ratio:3/4;object-fit:cover;object-position:center 22%}
.id-reference-grid span{display:block;padding:12px;font-size:12px;line-height:1.6}
@media(max-width:760px){.id-reference-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}
.id-outfit-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}
.id-outfit-card{padding:0;overflow:hidden;text-align:left;border:1px solid var(--line);border-radius:16px;background:rgba(255,255,255,.03);transition:border-color 200ms var(--ease),background-color 200ms var(--ease),transform 220ms var(--ease)}
.id-outfit-card:hover{transform:translateY(-2px);border-color:rgba(200,228,255,.45)}
.id-outfit-card.active{border-color:var(--accent-warm);background:var(--accent-warm-soft)}
.id-outfit-visual{height:220px;position:relative;overflow:hidden;background:radial-gradient(circle at 50% 40%,rgba(200,228,255,.12),#09101c 75%)}
.id-outfit-visual>img,.id-original-preview>img{height:100%;width:100%;object-fit:cover;object-position:center 27%}
.id-outfit-visual>img{object-fit:contain;object-position:center}
.id-original-preview{height:100%;display:grid;place-items:center;color:var(--accent)}
.id-original-preview>img{grid-area:1/1}
.id-cloud-badge{position:absolute;left:12px;bottom:12px;padding:5px 10px;border:1px solid rgba(214,232,255,.28);border-radius:999px;background:rgba(8,14,24,.78);backdrop-filter:blur(14px);font-size:12px;color:#eaf2ff}
.id-outfit-copy{position:relative;display:flex;flex-direction:column;gap:6px;min-height:79px;padding:15px 40px 15px 16px}
.id-outfit-copy strong{font-size:15px;font-weight:600;color:var(--text-primary)}
.id-outfit-copy small{font-size:13px;line-height:1.5;color:var(--muted)}
.id-outfit-copy svg{position:absolute;right:14px;top:17px;color:var(--accent-warm)}
.id-warning{color:#f5cc85}
@media(max-width:760px){.id-outfit-grid{grid-template-columns:repeat(3,minmax(0,1fr));gap:7px}.id-outfit-visual{height:135px}.id-outfit-copy{min-height:116px;padding:12px 8px}.id-outfit-copy strong{font-size:13px}.id-outfit-copy small{font-size:11px}.id-outfit-copy svg{right:8px;top:12px;width:13px}.id-cloud-badge{left:5px;bottom:6px;padding:4px 6px;font-size:10px}}
@media(max-width:410px){.id-outfit-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.id-outfit-grid .id-outfit-card:first-child{grid-column:1/-1}.id-outfit-grid .id-outfit-card:first-child .id-outfit-visual{height:110px}}
@media(prefers-reduced-motion:reduce){.id-outfit-card{transition:none}}
.id-extra-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:20px;margin-top:20px}
.purpose-report{margin-top:16px;padding-top:14px;border-top:1px solid var(--line)}
.purpose-summary{font-size:13px;color:#ffd09b;margin:0 0 12px}.purpose-summary.ok{color:var(--accent-warm)}
.purpose-list{list-style:none;padding:0;margin:0;display:grid;gap:10px}
.purpose-list li{padding:10px 12px;border-radius:10px;border:1px solid #ffb8aa44;background:#ffb8aa0a;display:grid;gap:4px;font-size:13px}
.purpose-list li.ok{border-color:rgba(200,228,255,.32);background:var(--accent-cool-soft)}
.purpose-list small{color:var(--muted);font-size:12px}
.batch-group{margin-bottom:14px}.batch-group small{display:block;color:var(--muted);font-size:13px;margin-bottom:8px}
.batch-active{border-color:var(--accent-warm)!important;color:var(--accent-warm)!important;background:var(--accent-warm-soft)!important}
@media(max-width:960px){.id-extra-grid{grid-template-columns:1fr}}
</style>
