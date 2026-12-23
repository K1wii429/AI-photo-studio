<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue';
import { useRouter } from 'vue-router';
import {
  ArrowRight, Check, Compass, Crosshair, Eye, EyeOff, Image as ImageIcon,
  Layers, Palette, RotateCcw, Save, Scissors, SlidersHorizontal, Sparkles, Upload,
} from 'lucide-vue-next';
import { request, requestPreview, session, useRemote } from '../../live/api';
import ErrorNotice from '../../live/ErrorNotice.vue';
import MockNotice from '../../live/MockNotice.vue';
import Dialog from '../user/Dialog.vue';
import { imageFromPaste, isEditingText } from '../../lib/clipboardImage';

const router = useRouter();
const fileInput = ref(null);
const bgInput = ref(null);
const stageViewport = ref(null);
const mainImgRef = ref(null);

// Photo pipeline state: initialPhoto (first upload) -> workingPhoto (current base after stacked applies)
const file = ref(null);
const localObjectUrl = ref('');
const initialPhoto = ref(null);
const workingPhoto = ref(null);
const baseBlobUrl = ref('');
const previewBlobUrl = ref('');
const previewMeta = ref({ mock: false, rollBefore: null, appliedAngle: null });
const quality = ref(null);
const editHistoryCount = ref(0);

// UI & status state
const mode = ref('beautify');
const consent = ref(false);
const uploading = ref(false);
const previewing = ref(false);
const committing = ref(false);
const phase = ref('');
const error = ref('');
const toast = ref('');
let toastTimer = null;

// Compare & interaction state
const compareSplit = ref(false);
const splitPos = ref(50);
const draggingSplit = ref(false);
const holdingOriginal = ref(false);
const showHealMarkers = ref(true);

// Heal brush live cursor & geometry
const imageBox = reactive({ drawX: 0, drawY: 0, drawW: 0, drawH: 0, ready: false });
const hoverCursor = reactive({ active: false, x: 0, y: 0 });
const brushPreviewPulse = ref(false);
const lastSpotFlash = ref(null);
let brushPreviewTimer = null;
let spotFlashTimer = null;

// Dialog state (mode switch confirmation + save work modal)
const pendingSwitchMode = ref('');
const saveDialogOpen = ref(false);
const workTitle = ref('人像精修照片');

const bgTemplates = useRemote('/templates?category=background');

// 7 local processing modes
const modes = [
  { key: 'beautify', name: '人像美颜', icon: SlidersHorizontal, desc: '实时调节磨皮、肤色、光影与细节层次' },
  { key: 'retouch', name: '五官精修', icon: Sparkles, desc: '478 点人脸定位微调五官形态，保持原有肤色' },
  { key: 'heal', name: '局部修瑕', icon: Crosshair, desc: '画笔圈选斑点痘印，实时局部纹理修复' },
  { key: 'pose', name: '姿态扶正', icon: Compass, desc: '自动检测头部倾角并水平扶正、居中构图' },
  { key: 'style', name: '风格迁移', icon: Palette, desc: '六款保身份艺术风格，自由调节融合强度' },
  { key: 'matting', name: '透明抠图', icon: Scissors, desc: '去除原始背景输出透明底 PNG 与发丝精修' },
  { key: 'background', name: '背景替换', icon: ImageIcon, desc: '纯色、影棚场景模板或上传自定义背景图' },
];

// Mode 1: Beautify (clean zero defaults so raw image matches before user edits)
const beautyClean = {
  smooth: 0, whiten: 0, brightness: 0, contrast: 0,
  highlights: 0, shadows: 0, warmth: 0, saturation: 0, sharpness: 0,
};
const beauty = ref({ ...beautyClean });
const selectedBeautyPreset = ref('origin');
const beautyPresets = [
  { key: 'origin', name: '原图归零', values: { ...beautyClean } },
  { key: 'natural', name: '自然原生', values: { ...beautyClean, smooth: 4 } },
  { key: 'clear', name: '清透日常', values: { ...beautyClean, smooth: 5, whiten: 2, shadows: 18, warmth: 4, saturation: 5 } },
  { key: 'studio', name: '影棚质感', values: { ...beautyClean, smooth: 3, contrast: 10, highlights: -14, shadows: 10, sharpness: 3 } },
];
const beautyGroups = [
  { name: '肌肤质感', items: [['smooth', '保边磨皮', 0, 10], ['whiten', '肤色提亮', 0, 10]] },
  { name: '影调层次', items: [['brightness', '亮度', -100, 100], ['contrast', '对比度', -100, 100], ['highlights', '高光', -100, 100], ['shadows', '阴影', -100, 100]] },
  { name: '色彩细节', items: [['warmth', '冷暖色温', -100, 100], ['saturation', '饱和度', -100, 100], ['sharpness', '清晰锐度', 0, 10]] },
];

// Mode 2: Five-feature retouch (strictly zero defaults -> zero unintended face/color change)
const retouchClean = { eye_enlarge: 0, face_slim: 0, nose_refine: 0, eye_brighten: 0, lip_enhance: 0 };
const retouch = ref({ ...retouchClean });
const selectedRetouchPreset = ref('zero');
const retouchPresets = [
  { key: 'zero', name: '归零原貌', values: { ...retouchClean } },
  { key: 'subtle', name: '轻柔微调', values: { eye_enlarge: 16, face_slim: 12, nose_refine: 8, eye_brighten: 20, lip_enhance: 12 } },
  { key: 'studio', name: '精致上镜', values: { eye_enlarge: 28, face_slim: 22, nose_refine: 16, eye_brighten: 32, lip_enhance: 22 } },
];
const retouchSliders = [
  ['eye_enlarge', '自然大眼', 0, 100],
  ['face_slim', '下颌瘦脸', 0, 100],
  ['nose_refine', '鼻翼收敛', 0, 100],
  ['eye_brighten', '眼周提神', 0, 100],
  ['lip_enhance', '自然润唇', 0, 100],
];

// Mode 3: Local blemish heal
const healSpots = ref([]);
const healRadius = ref(0.022);

// Mode 4: Pose optimize
const poseClean = { auto_level: true, center_face: true, use_override: false, angle_override: 0 };
const pose = ref({ ...poseClean });

// Mode 5: Local style transfer
const styleClean = { style: 'film_warm', intensity: 0.7 };
const styleOpts = ref({ ...styleClean });
const stylePresets = [
  { key: 'film_warm', name: '复古胶片暖调', note: '琥珀暖光层次' },
  { key: 'studio_bw', name: '黑白影棚肖像', note: '高反差影棚黑白' },
  { key: 'oil_paint', name: '古典油画质感', note: '柔和笔触厚重感' },
  { key: 'watercolor', name: '清透水彩插画', note: '通透淡彩边缘' },
  { key: 'new_chinese', name: '新中式雅韵', note: '低饱和宣纸暗角' },
  { key: 'cyber_neon', name: '赛博霓虹光影', note: '冷青洋红双色' },
];

// Mode 6: Matting
const mattingOpts = ref({ hair_refine: true });

// Mode 7: Background replacement
const bgClean = { color: 'white', template_id: 0, tone_match: 0.65, shadow: true, hair_refine: true };
const background = ref({ ...bgClean });
const customBgFile = ref(null);
const customBgPreview = ref('');
const bgColors = [
  ['white', '纯白', '#f8fafc'],
  ['blue', '证件蓝', '#438fd2'],
  ['red', '证件红', '#ca4149'],
  ['gray', '高级灰', '#8d9197'],
  ['gradient', '影棚渐变', 'linear-gradient(160deg,#d7e2f1,#f8fafc)'],
];

// Computed helpers
const activeModeObj = computed(() => modes.find(m => m.key === mode.value) || modes[0]);
const pendingModeObj = computed(() => modes.find(m => m.key === pendingSwitchMode.value) || null);
const hasPhoto = computed(() => Boolean(localObjectUrl.value || baseBlobUrl.value));
const baseDisplayUrl = computed(() => baseBlobUrl.value || localObjectUrl.value);
const hasLivePreview = computed(() => Boolean(previewBlobUrl.value));
const activeDisplayUrl = computed(() => {
  if (holdingOriginal.value) return baseDisplayUrl.value;
  return previewBlobUrl.value || baseDisplayUrl.value;
});
const busy = computed(() => uploading.value || committing.value);

const modeDirty = computed(() => {
  if (!workingPhoto.value) return false;
  if (mode.value === 'beautify') {
    return Object.keys(beautyClean).some(k => beauty.value[k] !== 0);
  }
  if (mode.value === 'retouch') {
    return Object.keys(retouchClean).some(k => retouch.value[k] !== 0);
  }
  if (mode.value === 'heal') {
    return healSpots.value.length > 0;
  }
  if (mode.value === 'pose') {
    return Boolean(
      previewBlobUrl.value && (
        pose.value.auto_level || pose.value.center_face || (pose.value.use_override && pose.value.angle_override !== 0)
      ),
    );
  }
  if (mode.value === 'style' || mode.value === 'matting' || mode.value === 'background') {
    return Boolean(previewBlobUrl.value);
  }
  return false;
});

const brushDiameterPx = computed(() => {
  const refSide = Math.min(imageBox.drawW, imageBox.drawH);
  if (!refSide) return 24;
  return Math.max(8, Math.round(2 * healRadius.value * refSide));
});

const brushRingStyle = computed(() => {
  const d = brushDiameterPx.value;
  if (hoverCursor.active) {
    return {
      width: d + 'px',
      height: d + 'px',
      left: hoverCursor.x + 'px',
      top: hoverCursor.y + 'px',
    };
  }
  return {
    width: d + 'px',
    height: d + 'px',
    left: (imageBox.drawX + imageBox.drawW / 2) + 'px',
    top: (imageBox.drawY + imageBox.drawH / 2) + 'px',
  };
});

const canShowCompareSplit = computed(() => (
  compareSplit.value && hasLivePreview.value && !holdingOriginal.value && mode.value !== 'heal'
));

const statusSummary = computed(() => {
  if (uploading.value) return '正在载入照片并执行人像检测…';
  if (committing.value) return phase.value || '正在生成高清结果…';
  if (previewing.value) return '正在实时渲染预览…';
  if (mode.value === 'heal') {
    return healSpots.value.length
      ? `已标记 ${healSpots.value.length} 处瑕疵并实时修复，可继续点击微调`
      : '移动鼠标查看画笔大小，直接点击照片上的瑕疵即可实时修复';
  }
  if (mode.value === 'pose' && previewMeta.value.appliedAngle !== null) {
    return `检测到原图倾角 ${previewMeta.value.rollBefore ?? 0}°，已实时纠偏 ${previewMeta.value.appliedAngle}°`;
  }
  if (quality.value) {
    if (quality.value.passed) {
      return editHistoryCount.value > 0
        ? `已叠加 ${editHistoryCount.value} 步精修 · 照片检测通过`
        : '照片检测通过 · 拖动右侧滑块自动实时更新';
    }
    return (quality.value.issues || []).join('；') || '当前照片未通过人像质量检测';
  }
  if (hasPhoto.value && !consent.value) return '请在右侧勾选本地处理授权以开启实时预览';
  return '本地 CPU 实时精修 · 照片不出站，无需发送云端';
});

// Internal controllers & lifecycle
let alive = true;
let photoVersion = 0;
let previewSeq = 0;
let debounceTimer = null;
let uploadController = null;
let previewController = null;
let commitController = null;
let baseFetchController = null;
let resizeObserver = null;

function showToast(message) {
  toast.value = message;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { toast.value = ''; }, 3200);
}

function revokePreview() {
  if (previewBlobUrl.value) {
    URL.revokeObjectURL(previewBlobUrl.value);
    previewBlobUrl.value = '';
  }
  previewMeta.value = { mock: false, rollBefore: null, appliedAngle: null };
}

function revokeBaseBlob() {
  if (baseBlobUrl.value) {
    URL.revokeObjectURL(baseBlobUrl.value);
    baseBlobUrl.value = '';
  }
}

function clearCustomBg() {
  if (customBgPreview.value) URL.revokeObjectURL(customBgPreview.value);
  customBgPreview.value = '';
  customBgFile.value = null;
  if (bgInput.value) bgInput.value.value = '';
}

function abortPreview() {
  clearTimeout(debounceTimer);
  previewController?.abort();
  previewController = null;
  previewing.value = false;
}

function resetModeParams(targetMode = mode.value) {
  if (targetMode === 'beautify') {
    beauty.value = { ...beautyClean };
    selectedBeautyPreset.value = 'origin';
  } else if (targetMode === 'retouch') {
    retouch.value = { ...retouchClean };
    selectedRetouchPreset.value = 'zero';
  } else if (targetMode === 'heal') {
    healSpots.value = [];
  } else if (targetMode === 'pose') {
    pose.value = { ...poseClean };
  } else if (targetMode === 'style') {
    styleOpts.value = { ...styleClean };
  } else if (targetMode === 'matting') {
    mattingOpts.value = { hair_refine: true };
  } else if (targetMode === 'background') {
    clearCustomBg();
    background.value = { ...bgClean };
  }
}

function clearAllPhotoState() {
  photoVersion++;
  abortPreview();
  uploadController?.abort();
  commitController?.abort();
  baseFetchController?.abort();
  uploading.value = false;
  committing.value = false;
  phase.value = '';
  if (localObjectUrl.value) {
    URL.revokeObjectURL(localObjectUrl.value);
    localObjectUrl.value = '';
  }
  revokeBaseBlob();
  revokePreview();
  file.value = null;
  initialPhoto.value = null;
  workingPhoto.value = null;
  quality.value = null;
  editHistoryCount.value = 0;
  resetModeParams('beautify');
  resetModeParams('retouch');
  resetModeParams('heal');
  imageBox.ready = false;
}

async function loadBaseImageBlob(webPath) {
  baseFetchController?.abort();
  baseFetchController = new AbortController();
  const active = baseFetchController;
  const token = localStorage.getItem('token') || '';
  const response = await fetch(webPath, {
    headers: token ? { Authorization: 'Bearer ' + token } : {},
    signal: active.signal,
  });
  if (!response.ok) throw new Error('无法加载当前底图');
  const blob = await response.blob();
  if (active.signal.aborted || !alive) return;
  const nextUrl = URL.createObjectURL(blob);
  revokeBaseBlob();
  baseBlobUrl.value = nextUrl;
  await nextTick();
  updateImageBox();
}

async function ensureUploadedAndChecked() {
  if (!file.value || !consent.value || !session.loggedIn) return false;
  if (workingPhoto.value) return true;
  uploadController?.abort();
  const active = new AbortController();
  uploadController = active;
  const ver = photoVersion;
  uploading.value = true;
  error.value = '';
  try {
    const body = new FormData();
    body.append('file', file.value);
    body.append('consent', 'true');
    body.append('local_only', 'true');
    const photo = await request('/photos/upload', { method: 'POST', body, signal: active.signal });
    if (active.signal.aborted || !alive || ver !== photoVersion) return false;
    initialPhoto.value = photo;
    workingPhoto.value = photo;
    editHistoryCount.value = 0;
    await loadBaseImageBlob(photo.path);
    if (active.signal.aborted || !alive || ver !== photoVersion) return false;
    const checked = await request('/ai/check', { method: 'POST', body: { photo_id: photo.id, mode: 'creative' }, signal: active.signal });
    if (active.signal.aborted || !alive || ver !== photoVersion) return false;
    quality.value = checked;
    return true;
  } catch (e) {
    if (alive && !active.signal.aborted && e.name !== 'AbortError') {
      error.value = e.message || '照片载入失败，请重试';
    }
    return false;
  } finally {
    if (uploadController === active) {
      uploadController = null;
      uploading.value = false;
    }
  }
}

async function selectFile(nextFile) {
  if (!nextFile || busy.value) return;
  if (!session.loggedIn) return router.push('/login');
  error.value = '';
  try {
    if (!['image/jpeg', 'image/png', 'image/webp'].includes(nextFile.type) || nextFile.size > 10485760) {
      throw new Error('请选择 10MB 以内的 JPG、PNG 或 WebP 照片。');
    }
    const bitmap = await createImageBitmap(nextFile);
    const valid = bitmap.width >= 128 && bitmap.height >= 128
      && Math.max(bitmap.width, bitmap.height) <= 10000
      && bitmap.width * bitmap.height <= 24000000;
    bitmap.close();
    if (!valid) throw new Error('图片边长须在 128 至 10000 像素之间，且不超过 2400 万像素。');
    clearAllPhotoState();
    file.value = nextFile;
    localObjectUrl.value = URL.createObjectURL(nextFile);
    await nextTick();
    updateImageBox();
    if (consent.value) {
      const ok = await ensureUploadedAndChecked();
      if (ok) scheduleLivePreview(40);
    }
  } catch (e) {
    error.value = e.message || '无法读取所选照片';
  } finally {
    if (fileInput.value) fileInput.value.value = '';
  }
}

function selectCustomBg(nextFile) {
  if (!nextFile || busy.value) return;
  error.value = '';
  if (!['image/jpeg', 'image/png', 'image/webp'].includes(nextFile.type) || nextFile.size > 10485760) {
    error.value = '自定义背景请选择 10MB 以内的 JPG、PNG 或 WebP 图片。';
    return;
  }
  clearCustomBg();
  background.value.template_id = 0;
  customBgFile.value = nextFile;
  customBgPreview.value = URL.createObjectURL(nextFile);
  scheduleLivePreview(80);
}

// Live debounced preview engine
function currentModeNeedsServerPreview() {
  if (!workingPhoto.value) return false;
  if (mode.value === 'beautify') {
    return Object.keys(beautyClean).some(k => beauty.value[k] !== 0);
  }
  if (mode.value === 'retouch') {
    return Object.keys(retouchClean).some(k => retouch.value[k] !== 0);
  }
  if (mode.value === 'heal') {
    return healSpots.value.length > 0;
  }
  if (mode.value === 'pose') {
    return Boolean(pose.value.auto_level || pose.value.center_face || (pose.value.use_override && pose.value.angle_override !== 0));
  }
  return ['style', 'matting', 'background'].includes(mode.value);
}

function buildPreviewParams() {
  if (mode.value === 'beautify') return { ...beauty.value };
  if (mode.value === 'retouch') return { ...retouch.value };
  if (mode.value === 'heal') return { spots: healSpots.value };
  if (mode.value === 'pose') {
    return {
      auto_level: pose.value.auto_level,
      center_face: pose.value.center_face,
      angle_override: pose.value.use_override ? pose.value.angle_override : null,
    };
  }
  if (mode.value === 'style') return { ...styleOpts.value };
  if (mode.value === 'matting') return { hair_refine: mattingOpts.value.hair_refine };
  const bgParams = {
    color: background.value.color,
    tone_match: background.value.tone_match,
    shadow: background.value.shadow,
    hair_refine: background.value.hair_refine,
  };
  if (background.value.template_id) bgParams.template_id = background.value.template_id;
  return bgParams;
}

function scheduleLivePreview(delay = 200) {
  clearTimeout(debounceTimer);
  if (!workingPhoto.value || !consent.value || committing.value) return;
  if (!currentModeNeedsServerPreview()) {
    abortPreview();
    revokePreview();
    return;
  }
  debounceTimer = setTimeout(() => { runLivePreview(); }, delay);
}

async function runLivePreview() {
  if (!workingPhoto.value || !consent.value || committing.value) return;
  if (!currentModeNeedsServerPreview()) {
    revokePreview();
    return;
  }
  previewController?.abort();
  const active = new AbortController();
  previewController = active;
  const seq = ++previewSeq;
  const ver = photoVersion;
  const activeMode = mode.value;
  previewing.value = true;
  error.value = '';
  try {
    let response;
    if (activeMode === 'background' && customBgFile.value) {
      const form = new FormData();
      form.append('photo_id', String(workingPhoto.value.id));
      form.append('background_file', customBgFile.value);
      form.append('tone_match', String(background.value.tone_match));
      form.append('shadow', String(background.value.shadow));
      form.append('hair_refine', String(background.value.hair_refine));
      response = await requestPreview('/ai/preview-background-custom', { body: form, signal: active.signal });
    } else {
      response = await requestPreview('/ai/preview-local', {
        body: { photo_id: workingPhoto.value.id, mode: activeMode, params: buildPreviewParams() },
        signal: active.signal,
      });
    }
    if (active.signal.aborted || !alive || seq !== previewSeq || ver !== photoVersion || activeMode !== mode.value) return;
    const nextUrl = URL.createObjectURL(response.blob);
    revokePreview();
    previewBlobUrl.value = nextUrl;
    previewMeta.value = {
      mock: response.mock,
      rollBefore: response.rollBefore !== null ? Number(response.rollBefore) : null,
      appliedAngle: response.appliedAngle !== null ? Number(response.appliedAngle) : null,
    };
  } catch (e) {
    if (alive && !active.signal.aborted && e.name !== 'AbortError') {
      error.value = e.message || '实时预览渲染失败';
    }
  } finally {
    if (previewController === active) {
      previewController = null;
      previewing.value = false;
    }
  }
}

// Full-resolution commit to backend (used for "应用到当前底图", "保存至作品", and mode-switch retention)
async function commitCurrentModeFullRes() {
  if (!workingPhoto.value) {
    const ok = await ensureUploadedAndChecked();
    if (!ok || !workingPhoto.value) return null;
  }
  if (!quality.value?.passed && ['beautify', 'retouch', 'pose', 'matting', 'background'].includes(mode.value)) {
    throw new Error((quality.value?.issues || []).join('；') || '当前照片未通过质量检测，请更换清晰正面照片。');
  }
  abortPreview();
  commitController?.abort();
  const active = new AbortController();
  commitController = active;
  committing.value = true;
  phase.value = `正在高清渲染${activeModeObj.value.name}…`;
  error.value = '';
  try {
    const pid = workingPhoto.value.id;
    let output;
    if (mode.value === 'beautify') {
      output = await request('/ai/beautify', { method: 'POST', body: { photo_id: pid, ...beauty.value }, signal: active.signal });
    } else if (mode.value === 'retouch') {
      output = await request('/ai/retouch-features', { method: 'POST', body: { photo_id: pid, ...retouch.value }, signal: active.signal });
    } else if (mode.value === 'heal') {
      if (!healSpots.value.length) throw new Error('请先在左侧照片上点击标记需要修瑕的位置。');
      output = await request('/ai/blemish-heal', { method: 'POST', body: { photo_id: pid, spots: healSpots.value }, signal: active.signal });
    } else if (mode.value === 'pose') {
      output = await request('/ai/pose-optimize', {
        method: 'POST',
        body: {
          photo_id: pid,
          auto_level: pose.value.auto_level,
          center_face: pose.value.center_face,
          angle_override: pose.value.use_override ? pose.value.angle_override : null,
        },
        signal: active.signal,
      });
    } else if (mode.value === 'style') {
      output = await request('/ai/style-transfer', { method: 'POST', body: { photo_id: pid, ...styleOpts.value }, signal: active.signal });
    } else if (mode.value === 'matting') {
      output = await request('/ai/matting', { method: 'POST', body: { photo_id: pid, hair_refine: mattingOpts.value.hair_refine }, signal: active.signal });
    } else if (mode.value === 'background' && customBgFile.value) {
      const form = new FormData();
      form.append('photo_id', String(pid));
      form.append('background_file', customBgFile.value);
      form.append('tone_match', String(background.value.tone_match));
      form.append('shadow', String(background.value.shadow));
      form.append('hair_refine', String(background.value.hair_refine));
      output = await request('/ai/replace-background-custom', { method: 'POST', body: form, signal: active.signal });
    } else {
      const body = {
        photo_id: pid,
        color: background.value.color,
        tone_match: background.value.tone_match,
        shadow: background.value.shadow,
        hair_refine: background.value.hair_refine,
      };
      if (background.value.template_id) body.template_id = background.value.template_id;
      output = await request('/ai/replace-background', { method: 'POST', body, signal: active.signal });
    }
    if (active.signal.aborted || !alive) return null;
    if (!output?.image_path || !Number.isInteger(output?.processed_id)) {
      throw new Error('服务未返回可保存的处理结果，请重试。');
    }
    return output;
  } finally {
    if (commitController === active) {
      commitController = null;
      committing.value = false;
      phase.value = '';
    }
  }
}

async function applyToWorkingBase() {
  if (busy.value || !modeDirty.value) return;
  try {
    const output = await commitCurrentModeFullRes();
    if (!output) return;
    workingPhoto.value = { ...workingPhoto.value, id: output.processed_id, path: output.image_path };
    editHistoryCount.value += 1;
    await loadBaseImageBlob(output.image_path);
    revokePreview();
    resetModeParams(mode.value);
    showToast(`已将「${activeModeObj.value.name}」应用到当前底图，可继续叠加其他精修`);
  } catch (e) {
    if (alive && e.name !== 'AbortError') error.value = e.message || '应用效果失败';
  }
}

async function restoreInitialPhoto() {
  if (busy.value || !initialPhoto.value) return;
  abortPreview();
  revokePreview();
  workingPhoto.value = initialPhoto.value;
  editHistoryCount.value = 0;
  resetModeParams(mode.value);
  await loadBaseImageBlob(initialPhoto.value.path);
  showToast('已恢复为最初上传的原图');
}

function openSaveDialog() {
  if (!workingPhoto.value || busy.value) return;
  if (!modeDirty.value && editHistoryCount.value === 0) {
    error.value = '请先调整至少一项精修效果后再保存至我的作品。';
    return;
  }
  workTitle.value = `精修作品 · ${activeModeObj.value.name}`;
  saveDialogOpen.value = true;
}

async function confirmSaveWork() {
  if (busy.value || !workingPhoto.value) return;
  saveDialogOpen.value = false;
  try {
    let processedId = workingPhoto.value.id;
    if (modeDirty.value) {
      const output = await commitCurrentModeFullRes();
      if (!output) return;
      if (output.mock) throw new Error('当前为模拟演示结果，暂不可保存为正式作品。');
      processedId = output.processed_id;
    }
    committing.value = true;
    phase.value = '正在保存至我的作品…';
    const work = await request('/works/local', {
      method: 'POST',
      body: { processed_id: processedId, title: workTitle.value.trim() || '人像精修照片' },
    });
    committing.value = false;
    phase.value = '';
    if (alive) router.push('/editor/' + work.id);
  } catch (e) {
    committing.value = false;
    phase.value = '';
    if (alive && e.name !== 'AbortError') error.value = e.message || '保存作品失败';
  }
}

// Mode switching with unsaved-changes confirmation
function requestModeSwitch(targetKey) {
  if (busy.value || targetKey === mode.value) return;
  if (modeDirty.value && workingPhoto.value) {
    pendingSwitchMode.value = targetKey;
    return;
  }
  switchToModeDirect(targetKey);
}

function switchToModeDirect(targetKey) {
  abortPreview();
  revokePreview();
  resetModeParams(mode.value);
  mode.value = targetKey;
  pendingSwitchMode.value = '';
  hoverCursor.active = false;
  if (workingPhoto.value && consent.value && ['pose', 'style', 'matting', 'background'].includes(targetKey)) {
    scheduleLivePreview(80);
  }
}

async function switchApplyAndContinue() {
  const target = pendingSwitchMode.value;
  if (!target || busy.value) return;
  pendingSwitchMode.value = '';
  try {
    const output = await commitCurrentModeFullRes();
    if (!output) return;
    workingPhoto.value = { ...workingPhoto.value, id: output.processed_id, path: output.image_path };
    editHistoryCount.value += 1;
    await loadBaseImageBlob(output.image_path);
    switchToModeDirect(target);
    showToast('已保留上一步效果并切换模式');
  } catch (e) {
    if (alive && e.name !== 'AbortError') error.value = e.message || '保留当前效果失败';
  }
}

async function switchSaveWorkAndContinue() {
  const target = pendingSwitchMode.value;
  if (!target || busy.value) return;
  const fromName = activeModeObj.value.name;
  pendingSwitchMode.value = '';
  try {
    const output = await commitCurrentModeFullRes();
    if (!output) return;
    if (output.mock) throw new Error('模拟结果暂不可保存至我的作品。');
    committing.value = true;
    phase.value = '正在保存作品…';
    await request('/works/local', {
      method: 'POST',
      body: { processed_id: output.processed_id, title: `精修作品 · ${fromName}` },
    });
    committing.value = false;
    phase.value = '';
    workingPhoto.value = { ...workingPhoto.value, id: output.processed_id, path: output.image_path };
    editHistoryCount.value += 1;
    await loadBaseImageBlob(output.image_path);
    switchToModeDirect(target);
    showToast(`已将「${fromName}」保存至我的作品并保留效果`);
  } catch (e) {
    committing.value = false;
    phase.value = '';
    if (alive && e.name !== 'AbortError') error.value = e.message || '保存作品失败';
  }
}

function switchDiscardAndContinue() {
  const target = pendingSwitchMode.value;
  if (!target) return;
  switchToModeDirect(target);
}

// Presets helpers
function applyBeautyPreset(preset) {
  beauty.value = { ...preset.values };
  selectedBeautyPreset.value = preset.key;
}

function applyRetouchPreset(preset) {
  retouch.value = { ...preset.values };
  selectedRetouchPreset.value = preset.key;
}

function resetSingleBeauty(key) {
  beauty.value[key] = 0;
  selectedBeautyPreset.value = 'custom';
}

function resetSingleRetouch(key) {
  retouch.value[key] = 0;
  selectedRetouchPreset.value = 'custom';
}

// Image box measurement for pixel-accurate brush outline & spot overlays
function updateImageBox() {
  const viewport = stageViewport.value;
  const img = mainImgRef.value;
  if (!viewport || !img || !img.naturalWidth || !img.naturalHeight) {
    imageBox.ready = false;
    return;
  }
  const vw = viewport.clientWidth;
  const vh = viewport.clientHeight;
  if (!vw || !vh) return;
  const boxRatio = vw / vh;
  const imgRatio = img.naturalWidth / img.naturalHeight;
  let drawW = vw;
  let drawH = vh;
  let drawX = 0;
  let drawY = 0;
  if (imgRatio > boxRatio) {
    drawH = vw / imgRatio;
    drawY = (vh - drawH) / 2;
  } else {
    drawW = vh * imgRatio;
    drawX = (vw - drawW) / 2;
  }
  imageBox.drawX = drawX;
  imageBox.drawY = drawY;
  imageBox.drawW = drawW;
  imageBox.drawH = drawH;
  imageBox.ready = true;
}

function isInsideImage(localX, localY) {
  return imageBox.ready
    && localX >= imageBox.drawX
    && localX <= imageBox.drawX + imageBox.drawW
    && localY >= imageBox.drawY
    && localY <= imageBox.drawY + imageBox.drawH;
}

function onStagePointerMove(event) {
  const viewport = stageViewport.value;
  if (!viewport) return;
  const rect = viewport.getBoundingClientRect();
  const localX = event.clientX - rect.left;
  const localY = event.clientY - rect.top;

  if (draggingSplit.value && canShowCompareSplit.value) {
    const pct = Math.max(0, Math.min(100, (localX / rect.width) * 100));
    splitPos.value = Math.round(pct);
    return;
  }

  if (mode.value === 'heal' && hasPhoto.value && !busy.value) {
    if (!imageBox.ready) updateImageBox();
    if (isInsideImage(localX, localY)) {
      hoverCursor.active = true;
      hoverCursor.x = localX;
      hoverCursor.y = localY;
    } else {
      hoverCursor.active = false;
    }
  } else {
    hoverCursor.active = false;
  }
}

function onStagePointerLeave() {
  hoverCursor.active = false;
  draggingSplit.value = false;
}

async function onStageClick(event) {
  if (mode.value !== 'heal' || !hasPhoto.value || busy.value) return;
  const viewport = stageViewport.value;
  if (!viewport) return;
  if (!imageBox.ready) updateImageBox();
  const rect = viewport.getBoundingClientRect();
  const localX = event.clientX - rect.left;
  const localY = event.clientY - rect.top;
  if (!isInsideImage(localX, localY)) return;

  if (!consent.value) {
    error.value = '请先在右侧勾选本地处理授权，再点击画面修瑕。';
    return;
  }
  if (!workingPhoto.value) {
    const ok = await ensureUploadedAndChecked();
    if (!ok) return;
  }
  if (healSpots.value.length >= 30) {
    error.value = '单次最多标记 30 处瑕疵，可先应用到底图再继续修瑕。';
    return;
  }
  const nx = Number(((localX - imageBox.drawX) / imageBox.drawW).toFixed(4));
  const ny = Number(((localY - imageBox.drawY) / imageBox.drawH).toFixed(4));
  const spot = { x: nx, y: ny, radius: healRadius.value };
  healSpots.value = [...healSpots.value, spot];
  lastSpotFlash.value = { x: localX, y: localY, d: brushDiameterPx.value, key: Date.now() };
  clearTimeout(spotFlashTimer);
  spotFlashTimer = setTimeout(() => { lastSpotFlash.value = null; }, 450);
}

function spotCircleStyle(spot) {
  const refSide = Math.min(imageBox.drawW, imageBox.drawH);
  const d = Math.max(8, Math.round(2 * spot.radius * refSide));
  return {
    width: d + 'px',
    height: d + 'px',
    left: (imageBox.drawX + spot.x * imageBox.drawW) + 'px',
    top: (imageBox.drawY + spot.y * imageBox.drawH) + 'px',
  };
}

function onHealRadiusInput() {
  if (!hasPhoto.value) return;
  if (!imageBox.ready) updateImageBox();
  brushPreviewPulse.value = true;
  clearTimeout(brushPreviewTimer);
  brushPreviewTimer = setTimeout(() => { brushPreviewPulse.value = false; }, 1100);
}

function startSplitDrag(event) {
  if (!canShowCompareSplit.value) return;
  draggingSplit.value = true;
  event.currentTarget.setPointerCapture?.(event.pointerId);
}

function stopSplitDrag() {
  draggingSplit.value = false;
}

// Drag-and-drop on upload dropzone
const dragOver = ref(false);
function onDropFile(event) {
  dragOver.value = false;
  const dropped = event.dataTransfer?.files?.[0];
  if (dropped) selectFile(dropped);
}

// Watchers for real-time updates
watch(consent, async checked => {
  if (checked && file.value && !workingPhoto.value && session.loggedIn) {
    const ok = await ensureUploadedAndChecked();
    if (ok) scheduleLivePreview(60);
  }
});

watch(beauty, () => {
  if (mode.value === 'beautify') scheduleLivePreview(180);
}, { deep: true });

watch(retouch, () => {
  if (mode.value === 'retouch') scheduleLivePreview(220);
}, { deep: true });

watch(healSpots, () => {
  if (mode.value === 'heal') scheduleLivePreview(120);
});

watch(pose, () => {
  if (mode.value === 'pose') scheduleLivePreview(220);
}, { deep: true });

watch(styleOpts, () => {
  if (mode.value === 'style') scheduleLivePreview(220);
}, { deep: true });

watch(mattingOpts, () => {
  if (mode.value === 'matting') scheduleLivePreview(160);
}, { deep: true });

watch(background, () => {
  if (mode.value === 'background') scheduleLivePreview(200);
}, { deep: true });

watch(() => session.loggedIn, loggedIn => {
  if (!loggedIn) {
    clearAllPhotoState();
    clearCustomBg();
    consent.value = false;
  }
});

watch(stageViewport, el => {
  resizeObserver?.disconnect();
  if (el && typeof ResizeObserver !== 'undefined') {
    resizeObserver = new ResizeObserver(() => updateImageBox());
    resizeObserver.observe(el);
  }
});

function pasteImage(event) {
  if (!session.loggedIn || busy.value || isEditingText(event.target)) return;
  const pasted = imageFromPaste(event);
  if (!pasted) return;
  event.preventDefault();
  selectFile(pasted);
}

onMounted(() => {
  window.addEventListener('paste', pasteImage);
  window.addEventListener('pointerup', stopSplitDrag);
});

onBeforeUnmount(() => {
  alive = false;
  window.removeEventListener('paste', pasteImage);
  window.removeEventListener('pointerup', stopSplitDrag);
  resizeObserver?.disconnect();
  clearTimeout(toastTimer);
  clearTimeout(brushPreviewTimer);
  clearTimeout(spotFlashTimer);
  clearAllPhotoState();
  clearCustomBg();
});
</script>

<template>
  <main class="page local-lab-page">
    <!-- Compact single-row workspace bar -->
    <header class="lab-bar">
      <div class="lab-brand">
        <h1>人像精修</h1>
      </div>

      <nav v-if="session.loggedIn" class="lab-tabs" role="tablist" aria-label="本地精修处理方式">
        <button
          v-for="item in modes"
          :key="item.key"
          role="tab"
          :aria-selected="mode === item.key"
          :class="{ active: mode === item.key }"
          :disabled="busy"
          @click="requestModeSwitch(item.key)"
        >
          <component :is="item.icon" :size="15" />
          <span>{{ item.name }}</span>
          <i v-if="mode === item.key && modeDirty" class="dirty-dot" aria-label="有未保存修改" />
        </button>
      </nav>

      <div class="lab-bar-actions">
        <button v-if="session.loggedIn && hasPhoto" class="button secondary compact-btn" :disabled="busy" @click="fileInput?.click()">
          <Upload :size="14" />更换照片
        </button>
        <RouterLink to="/studio" class="bar-link">创作工作台<ArrowRight :size="14" /></RouterLink>
      </div>
    </header>

    <ErrorNotice v-if="error" :error="error" class="lab-error" />

    <!-- Guest prompt -->
    <section v-if="!session.loggedIn" class="panel lab-login">
      <h2>登录后开启本地实时人像精修</h2>
      <p class="muted">七项本地处理均在服务端私有目录完成，拖动参数即时预览，结果仅本人可见。</p>
      <RouterLink to="/login" class="button primary">登录 / 注册<ArrowRight :size="16" /></RouterLink>
    </section>

    <!-- Locked-viewport two-column studio workspace -->
    <div v-else class="lab-stage">
      <input
        ref="fileInput"
        hidden
        type="file"
        accept="image/jpeg,image/png,image/webp"
        aria-label="选择本地处理照片"
        :disabled="busy"
        @change="selectFile($event.target.files?.[0])"
      />

      <!-- Left: Always-visible portrait stage -->
      <section class="lab-stage-left" aria-label="照片实时预览区">
        <div
          v-if="!hasPhoto"
          class="lab-dropzone"
          :class="{ over: dragOver }"
          @dragover.prevent="dragOver = true"
          @dragleave="dragOver = false"
          @drop.prevent="onDropFile"
        >
          <div class="dropzone-inner">
            <div class="dropzone-icon"><Upload :size="28" /></div>
            <h2>上传一张清晰人像开始精修</h2>
            <p>支持拖拽、点击上传或按 Ctrl/⌘+V 粘贴，JPG / PNG / WebP，10MB 以内</p>
            <label class="check-line dropzone-consent">
              <input v-model="consent" type="checkbox" />
              <span>同意在本站本地管线处理本人照片，不发送至云端</span>
            </label>
            <button class="button primary" :disabled="busy" @click="fileInput?.click()">
              <Upload :size="16" />选择照片
            </button>
          </div>
        </div>

        <template v-else>
          <div
            ref="stageViewport"
            class="lab-viewport"
            :class="{
              checkerboard: mode === 'matting',
              'heal-active': mode === 'heal' && hoverCursor.active,
            }"
            @pointermove="onStagePointerMove"
            @pointerleave="onStagePointerLeave"
            @click="onStageClick"
          >
            <img
              ref="mainImgRef"
              class="stage-image"
              :src="activeDisplayUrl"
              :alt="hasLivePreview ? activeModeObj.name + '实时预览' : '当前底图'"
              draggable="false"
              @load="updateImageBox"
            />

            <!-- Split comparison overlay -->
            <div
              v-if="canShowCompareSplit"
              class="stage-before"
              :style="{ clipPath: `inset(0 ${100 - splitPos}% 0 0)` }"
            >
              <img :src="baseDisplayUrl" alt="处理前原图" draggable="false" />
            </div>
            <div
              v-if="canShowCompareSplit"
              class="split-handle"
              :style="{ left: splitPos + '%' }"
              role="separator"
              aria-label="拖动对比原图与精修效果"
              @pointerdown.stop="startSplitDrag"
            >
              <span class="split-knob" />
            </div>
            <span v-if="canShowCompareSplit" class="stage-tag left">处理前</span>
            <span v-if="canShowCompareSplit" class="stage-tag right">精修后</span>

            <!-- Local Blemish Heal: clicked spot rings -->
            <template v-if="mode === 'heal' && showHealMarkers && imageBox.ready">
              <span
                v-for="(spot, idx) in healSpots"
                :key="idx"
                class="heal-spot-ring"
                :style="spotCircleStyle(spot)"
              />
            </template>

            <!-- Local Blemish Heal: click confirmation pulse -->
            <span
              v-if="lastSpotFlash"
              :key="lastSpotFlash.key"
              class="heal-spot-pulse"
              :style="{
                width: lastSpotFlash.d + 'px',
                height: lastSpotFlash.d + 'px',
                left: lastSpotFlash.x + 'px',
                top: lastSpotFlash.y + 'px',
              }"
            />

            <!-- Local Blemish Heal: live cursor brush outline -->
            <div
              v-if="mode === 'heal' && imageBox.ready && (hoverCursor.active || brushPreviewPulse)"
              class="heal-brush-outline"
              :style="brushRingStyle"
              aria-hidden="true"
            >
              <span class="heal-brush-dot" />
            </div>

            <!-- Live activity pill only while working -->
            <div v-if="uploading || previewing || committing" class="stage-busy-pill" role="status">
              <span class="pulse-dot" />
              {{ uploading ? '载入照片中…' : committing ? (phase || '高清生成中…') : '实时渲染中…' }}
            </div>
          </div>

          <!-- Compact bottom toolbar on canvas -->
          <div class="lab-canvas-footer">
            <div class="lab-canvas-status" :class="{ warn: quality && !quality.passed }">
              <Check v-if="quality?.passed && !previewing && !uploading" :size="15" />
              <span>{{ statusSummary }}</span>
            </div>

            <div class="lab-canvas-tools">
              <template v-if="mode === 'heal'">
                <button
                  class="tool-chip"
                  :class="{ active: showHealMarkers }"
                  @click="showHealMarkers = !showHealMarkers"
                >
                  <Eye v-if="showHealMarkers" :size="14" /><EyeOff v-else :size="14" />
                  <span>{{ showHealMarkers ? '隐藏标记' : '显示标记' }}</span>
                </button>
              </template>

              <button
                v-if="hasLivePreview"
                class="tool-chip"
                :class="{ active: holdingOriginal }"
                @pointerdown="holdingOriginal = true"
                @pointerup="holdingOriginal = false"
                @pointerleave="holdingOriginal = false"
                @pointercancel="holdingOriginal = false"
              >
                按住看原图
              </button>

              <template v-if="hasLivePreview && mode !== 'heal'">
                <label class="tool-toggle">
                  <input v-model="compareSplit" type="checkbox" />
                  <span>分屏对比</span>
                </label>
                <input
                  v-if="compareSplit"
                  v-model.number="splitPos"
                  class="split-range"
                  type="range"
                  min="0"
                  max="100"
                  aria-label="对比分界线位置"
                />
              </template>
            </div>
          </div>
        </template>
      </section>

      <!-- Right: Independently scrollable inspector drawer -->
      <aside class="inspector-drawer" aria-label="精修参数控制面板">
        <div class="drawer-head">
          <div class="drawer-title-row">
            <component :is="activeModeObj.icon" :size="18" class="accent-icon" />
            <h2>{{ activeModeObj.name }}</h2>
          </div>
          <p>{{ activeModeObj.desc }}</p>
        </div>

        <div class="drawer-body">
          <!-- Inline consent prompt if photo selected without prior consent -->
          <div v-if="hasPhoto && !consent" class="inline-consent-box">
            <label class="check-line">
              <input v-model="consent" type="checkbox" :disabled="busy" />
              <span>勾选同意在本站本地管线处理本人照片，立即开启实时预览</span>
            </label>
          </div>

          <MockNotice v-if="previewMeta.mock">当前抠图引擎处于演示模式，结果仅供实时参考。</MockNotice>

          <!-- Mode 1: Beautify -->
          <div v-if="mode === 'beautify'" class="control-stack">
            <div class="section-block">
              <div class="block-label">快速预设</div>
              <div class="preset-strip" role="group" aria-label="美颜预设">
                <button
                  v-for="preset in beautyPresets"
                  :key="preset.key"
                  :class="{ active: selectedBeautyPreset === preset.key }"
                  :disabled="busy"
                  @click="applyBeautyPreset(preset)"
                >
                  {{ preset.name }}
                </button>
              </div>
            </div>

            <div v-for="group in beautyGroups" :key="group.name" class="section-block">
              <div class="block-label">{{ group.name }}</div>
              <label v-for="[key, label, min, max] in group.items" :key="key" class="slider-row">
                <span class="slider-meta">
                  <span>{{ label }}</span>
                  <button
                    type="button"
                    class="val-readout"
                    :title="'点击归零' + label"
                    @click="resetSingleBeauty(key)"
                  >
                    {{ beauty[key] > 0 && min < 0 ? '+' : '' }}{{ beauty[key] }}
                  </button>
                </span>
                <input
                  v-model.number="beauty[key]"
                  type="range"
                  :aria-label="label"
                  :min="min"
                  :max="max"
                  step="1"
                  :disabled="busy || !hasPhoto"
                  @input="selectedBeautyPreset = 'custom'"
                />
              </label>
            </div>
          </div>

          <!-- Mode 2: Retouch features -->
          <div v-else-if="mode === 'retouch'" class="control-stack">
            <div class="section-block">
              <div class="block-label">快捷档位</div>
              <div class="preset-strip" role="group" aria-label="五官精修档位">
                <button
                  v-for="preset in retouchPresets"
                  :key="preset.key"
                  :class="{ active: selectedRetouchPreset === preset.key }"
                  :disabled="busy"
                  @click="applyRetouchPreset(preset)"
                >
                  {{ preset.name }}
                </button>
              </div>
            </div>

            <div class="section-block">
              <div class="block-label">五官精细微调</div>
              <label v-for="[key, label, min, max] in retouchSliders" :key="key" class="slider-row">
                <span class="slider-meta">
                  <span>{{ label }}</span>
                  <button
                    type="button"
                    class="val-readout"
                    :title="'点击归零' + label"
                    @click="resetSingleRetouch(key)"
                  >
                    {{ retouch[key] }}
                  </button>
                </span>
                <input
                  v-model.number="retouch[key]"
                  type="range"
                  :aria-label="label"
                  :min="min"
                  :max="max"
                  step="1"
                  :disabled="busy || !hasPhoto"
                  @input="selectedRetouchPreset = 'custom'"
                />
              </label>
            </div>

            <p class="drawer-hint">眼周提神仅优化明度通道、润唇限定于唇部内缘，不改变人物原有肤色。</p>
          </div>

          <!-- Mode 3: Local Blemish Heal -->
          <div v-else-if="mode === 'heal'" class="control-stack">
            <div class="section-block">
              <div class="block-label">画笔设置</div>
              <label class="slider-row">
                <span class="slider-meta">
                  <span>修瑕画笔直径</span>
                  <span class="val-readout">{{ Math.round(healRadius * 1000) / 10 }}%</span>
                </span>
                <input
                  v-model.number="healRadius"
                  type="range"
                  aria-label="修瑕画笔大小"
                  min="0.006"
                  max="0.06"
                  step="0.002"
                  :disabled="busy"
                  @input="onHealRadiusInput"
                />
              </label>
              <p class="drawer-hint">拖动画笔滑块或将鼠标移至左侧照片，即可实时看到准确画笔圆圈大小，点击瑕疵立即修复。</p>
            </div>

            <div class="section-block">
              <div class="block-label">已标记瑕疵（{{ healSpots.length }} / 30）</div>
              <div class="inline-actions">
                <button class="button secondary compact-btn" :disabled="busy || !healSpots.length" @click="healSpots = healSpots.slice(0, -1)">
                  <RotateCcw :size="14" />撤销上一点
                </button>
                <button class="button secondary compact-btn" :disabled="busy || !healSpots.length" @click="healSpots = []">
                  清空全部
                </button>
              </div>
              <label class="check-line mt-12">
                <input v-model="showHealMarkers" type="checkbox" />
                <span>在照片上显示已点击修瑕位置轮廓</span>
              </label>
            </div>
          </div>

          <!-- Mode 4: Pose Optimize -->
          <div v-else-if="mode === 'pose'" class="control-stack">
            <div class="section-block">
              <div class="block-label">构图与水平纠偏</div>
              <label class="check-line">
                <input v-model="pose.auto_level" type="checkbox" :disabled="busy || !hasPhoto" />
                <span>自动检测双眼水平倾角并扶正</span>
              </label>
              <label class="check-line">
                <input v-model="pose.center_face" type="checkbox" :disabled="busy || !hasPhoto" />
                <span>自动水平居中并平衡人像重心</span>
              </label>
              <label class="check-line">
                <input v-model="pose.use_override" type="checkbox" :disabled="busy || !hasPhoto" />
                <span>手动指定旋转角度微调</span>
              </label>
              <label v-if="pose.use_override" class="slider-row mt-12">
                <span class="slider-meta">
                  <span>手动旋转角度</span>
                  <span class="val-readout">{{ pose.angle_override > 0 ? '+' : '' }}{{ pose.angle_override }}°</span>
                </span>
                <input
                  v-model.number="pose.angle_override"
                  type="range"
                  aria-label="手动旋转角度"
                  min="-15"
                  max="15"
                  step="0.5"
                  :disabled="busy || !hasPhoto"
                />
              </label>
            </div>
            <p v-if="previewMeta.appliedAngle !== null" class="drawer-hint">
              原图倾角 {{ previewMeta.rollBefore ?? 0 }}°，当前实时应用旋转 {{ previewMeta.appliedAngle }}°。
            </p>
          </div>

          <!-- Mode 5: Style Transfer -->
          <div v-else-if="mode === 'style'" class="control-stack">
            <div class="section-block">
              <div class="block-label">艺术风格预设</div>
              <div class="style-grid">
                <button
                  v-for="item in stylePresets"
                  :key="item.key"
                  :class="{ active: styleOpts.style === item.key }"
                  :disabled="busy || !hasPhoto"
                  @click="styleOpts.style = item.key"
                >
                  <strong>{{ item.name }}</strong>
                  <small>{{ item.note }}</small>
                </button>
              </div>
            </div>

            <div class="section-block">
              <label class="slider-row">
                <span class="slider-meta">
                  <span>风格融合强度</span>
                  <span class="val-readout">{{ Math.round(styleOpts.intensity * 100) }}%</span>
                </span>
                <input
                  v-model.number="styleOpts.intensity"
                  type="range"
                  aria-label="风格融合强度"
                  min="0.1"
                  max="1"
                  step="0.05"
                  :disabled="busy || !hasPhoto"
                />
              </label>
            </div>
          </div>

          <!-- Mode 6: Matting -->
          <div v-else-if="mode === 'matting'" class="control-stack">
            <div class="section-block">
              <div class="block-label">透明背景选项</div>
              <label class="check-line">
                <input v-model="mattingOpts.hair_refine" type="checkbox" :disabled="busy || !hasPhoto" />
                <span>开启发丝边缘去溢色与柔和过渡精修</span>
              </label>
              <p class="drawer-hint mt-12">左图棋盘格仅用于示意透明区域，保存时输出完整 Alpha 透明通道 PNG。</p>
            </div>
          </div>

          <!-- Mode 7: Background Replacement -->
          <div v-else class="control-stack">
            <div class="section-block">
              <div class="block-label">纯色与影棚渐变</div>
              <div class="color-grid">
                <button
                  v-for="[code, label, swatch] in bgColors"
                  :key="code"
                  :class="{ active: !customBgFile && !background.template_id && background.color === code }"
                  :disabled="busy || !hasPhoto"
                  @click="clearCustomBg(); background.template_id = 0; background.color = code"
                >
                  <span class="swatch" :style="{ background: swatch }" />
                  <span>{{ label }}</span>
                </button>
              </div>
            </div>

            <div v-if="(bgTemplates.data || []).length" class="section-block">
              <div class="block-label">场景背景模板</div>
              <div class="tpl-grid">
                <button
                  v-for="tpl in bgTemplates.data"
                  :key="tpl.id"
                  :class="{ active: !customBgFile && background.template_id === tpl.id }"
                  :disabled="busy || !hasPhoto"
                  @click="clearCustomBg(); background.template_id = tpl.id"
                >
                  {{ tpl.name }}
                </button>
              </div>
            </div>

            <div class="section-block">
              <div class="block-label">自定义背景图</div>
              <input
                ref="bgInput"
                hidden
                type="file"
                accept="image/jpeg,image/png,image/webp"
                aria-label="上传自定义背景图"
                :disabled="busy || !hasPhoto"
                @change="selectCustomBg($event.target.files?.[0])"
              />
              <div class="inline-actions">
                <button class="button secondary compact-btn" :disabled="busy || !hasPhoto" @click="bgInput?.click()">
                  <Upload :size="14" />{{ customBgFile ? '更换背景图' : '上传本地背景' }}
                </button>
                <button v-if="customBgFile" class="text-action" :disabled="busy" @click="clearCustomBg(); scheduleLivePreview(80)">
                  移除自定义图
                </button>
              </div>
              <div v-if="customBgPreview" class="custom-bg-preview">
                <img :src="customBgPreview" alt="自定义背景缩略图" />
                <span>{{ customBgFile?.name }}</span>
              </div>
            </div>

            <div class="section-block">
              <div class="block-label">光影融合细节</div>
              <label class="slider-row">
                <span class="slider-meta">
                  <span>色调协调强度</span>
                  <span class="val-readout">{{ Math.round(background.tone_match * 100) }}%</span>
                </span>
                <input
                  v-model.number="background.tone_match"
                  type="range"
                  aria-label="色调协调强度"
                  min="0"
                  max="1"
                  step="0.05"
                  :disabled="busy || !hasPhoto"
                />
              </label>
              <label class="check-line">
                <input v-model="background.shadow" type="checkbox" :disabled="busy || !hasPhoto" />
                <span>保留自然人物投影</span>
              </label>
              <label class="check-line">
                <input v-model="background.hair_refine" type="checkbox" :disabled="busy || !hasPhoto" />
                <span>发丝边缘去溢色精修</span>
              </label>
            </div>
          </div>
        </div>

        <!-- Sticky bottom action bar inside right drawer -->
        <div class="drawer-foot">
          <div class="foot-utils">
            <button
              class="text-action"
              :disabled="busy || !modeDirty"
              @click="resetModeParams(mode); revokePreview()"
            >
              <RotateCcw :size="13" />重置当前参数
            </button>
            <button
              v-if="editHistoryCount > 0"
              class="text-action"
              :disabled="busy"
              @click="restoreInitialPhoto"
            >
              恢复初始原图
            </button>
          </div>
          <div class="foot-buttons">
            <button
              class="button secondary foot-apply"
              :disabled="busy || !modeDirty"
              @click="applyToWorkingBase"
            >
              <Layers :size="15" />应用到底图
            </button>
            <button
              class="button primary foot-save"
              :disabled="busy || !workingPhoto || (!modeDirty && editHistoryCount === 0) || previewMeta.mock"
              @click="openSaveDialog"
            >
              <Save :size="15" />保存至作品
            </button>
          </div>
        </div>
      </aside>
    </div>

    <!-- Mode-switch unsaved changes confirmation modal -->
    <Dialog v-if="pendingSwitchMode && pendingModeObj" title="切换处理方式前是否保留当前效果？" @close="pendingSwitchMode = ''">
      <p class="dialog-copy">
        当前「{{ activeModeObj.name }}」存在未应用的实时调节效果。切换到「{{ pendingModeObj.name }}」前，请选择处理方式：
      </p>
      <div class="switch-actions">
        <button class="button primary" :disabled="busy" @click="switchApplyAndContinue">
          <Layers :size="16" />保留效果并继续精修
        </button>
        <button class="button secondary" :disabled="busy || previewMeta.mock" @click="switchSaveWorkAndContinue">
          <Save :size="16" />保存至我的作品并切换
        </button>
        <button class="button secondary danger-btn" :disabled="busy" @click="switchDiscardAndContinue">
          不保存，直接切换
        </button>
      </div>
    </Dialog>

    <!-- Save work dialog -->
    <Dialog v-if="saveDialogOpen" title="保存精修作品" @close="saveDialogOpen = false">
      <label class="field">
        <span>作品名称</span>
        <input v-model="workTitle" type="text" maxlength="100" placeholder="输入作品标题" />
      </label>
      <p class="dialog-copy">将以原图全分辨率渲染并保存至「我的作品」，随后可继续排版、下载或分享。</p>
      <div class="dialog-row">
        <button class="button secondary" @click="saveDialogOpen = false">取消</button>
        <button class="button primary" :disabled="busy" @click="confirmSaveWork">
          <Save :size="16" />确认保存
        </button>
      </div>
    </Dialog>

    <div v-if="toast" class="toast" role="status">{{ toast }}</div>
  </main>
</template>

<style scoped>
.local-lab-page {
  padding: 94px clamp(16px, 2.6vw, 40px) 18px;
  max-width: 1640px;
  width: 100%;
  margin: 0 auto;
  height: 100dvh;
  min-height: 0;
  display: flex;
  flex-direction: column;
  gap: 14px;
  overflow: hidden;
}

/* Single-row compact header */
.lab-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-shrink: 0;
}
.lab-brand h1 {
  font-size: 20px;
  font-weight: 600;
  letter-spacing: -0.02em;
  margin: 0;
  white-space: nowrap;
}
.lab-tabs {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 4px;
  border-radius: 14px;
  background: #0d1624cc;
  border: 1px solid var(--line);
  overflow-x: auto;
  scrollbar-width: none;
}
.lab-tabs::-webkit-scrollbar {
  display: none;
}
.lab-tabs button {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 8px 13px;
  border-radius: 10px;
  font-size: 13px;
  font-weight: 500;
  color: #cbd5e1;
  white-space: nowrap;
  transition: background-color 180ms ease-out, color 180ms ease-out;
}
.lab-tabs button:not(:disabled):hover:not(.active) {
  background: #ffffff14;
  color: #ffffff;
}
.lab-tabs button.active {
  background: var(--accent);
  color: #091a2c;
  font-weight: 600;
}
.dirty-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #0b2540;
  flex-shrink: 0;
}
.lab-bar-actions {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-shrink: 0;
}
.compact-btn {
  min-height: 36px;
  padding: 7px 14px;
  font-size: 13px;
  gap: 7px;
}
.bar-link {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 13px;
  color: var(--muted);
  white-space: nowrap;
  transition: color 180ms ease-out;
}
.bar-link:hover {
  color: #ffffff;
}
.lab-error {
  flex-shrink: 0;
  margin: 0;
}
.lab-login {
  padding: 48px 36px;
  max-width: 560px;
}
.lab-login h2 {
  font-size: 24px;
  margin-bottom: 12px;
}
.lab-login .button {
  margin-top: 18px;
}

/* Main two-column locked workspace */
.lab-stage {
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: minmax(0, 1fr) 368px;
  gap: 16px;
}

/* Left fixed portrait stage */
.lab-stage-left {
  height: 100%;
  min-height: 0;
  display: flex;
  flex-direction: column;
  align-items: stretch;
  border-radius: 20px;
  border: 1px solid var(--line);
  background: #0d1522d6;
  overflow: hidden;
}
.lab-dropzone {
  flex: 1;
  width: 100%;
  display: grid;
  place-items: center;
  padding: 32px;
  transition: background-color 180ms ease-out, border-color 180ms ease-out;
}
.lab-dropzone.over {
  background: #172a4280;
}
.dropzone-inner {
  max-width: 440px;
  text-align: center;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 14px;
}
.dropzone-icon {
  width: 60px;
  height: 60px;
  border-radius: 18px;
  display: grid;
  place-items: center;
  background: #c0e5ff18;
  border: 1px solid #c0e5ff3d;
  color: var(--accent);
}
.dropzone-inner h2 {
  font-size: 22px;
  font-weight: 600;
  margin: 0;
}
.dropzone-inner p {
  font-size: 13px;
  color: var(--muted);
  margin: 0;
  line-height: 1.65;
}
.dropzone-consent {
  justify-content: center;
  text-align: left;
  font-size: 13px;
  color: #dde6f0;
  margin: 4px 0 6px;
}

.lab-viewport {
  position: relative;
  flex: 1;
  width: 100%;
  min-height: 0;
  background: #111822;
  overflow: hidden;
  user-select: none;
}
.lab-viewport.heal-active {
  cursor: none;
}
.checkerboard {
  background-color: #1f2731;
  background-image:
    linear-gradient(45deg, #ffffff0b 25%, transparent 25%),
    linear-gradient(-45deg, #ffffff0b 25%, transparent 25%),
    linear-gradient(45deg, transparent 75%, #ffffff0b 75%),
    linear-gradient(-45deg, transparent 75%, #ffffff0b 75%);
  background-size: 22px 22px;
  background-position: 0 0, 0 11px, 11px -11px, -11px 0;
}
.stage-image,
.stage-before img {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: contain;
  pointer-events: none;
}
.stage-before {
  position: absolute;
  inset: 0;
  background: #111822;
  pointer-events: none;
}
.split-handle {
  position: absolute;
  top: 0;
  bottom: 0;
  width: 24px;
  margin-left: -12px;
  cursor: ew-resize;
  z-index: 4;
  display: grid;
  place-items: center;
}
.split-handle::before {
  content: "";
  position: absolute;
  top: 0;
  bottom: 0;
  width: 2px;
  background: #ffffffdd;
  box-shadow: 0 0 8px #00000090;
}
.split-knob {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: #0d1624e8;
  border: 2px solid #ffffff;
  box-shadow: 0 2px 10px #00000080;
}
.stage-tag {
  position: absolute;
  top: 14px;
  padding: 4px 10px;
  border-radius: 8px;
  background: #09111bcc;
  border: 1px solid #ffffff26;
  font-size: 13px;
  color: #f1f5f9;
  pointer-events: none;
  z-index: 3;
}
.stage-tag.left { left: 14px; }
.stage-tag.right { right: 14px; }

/* Heal live brush & clicked spot markers */
.heal-brush-outline {
  position: absolute;
  transform: translate(-50%, -50%);
  border-radius: 50%;
  border: 1.5px solid #ffffff;
  box-shadow: 0 0 0 1px #08101cd9, inset 0 0 0 1px #08101c99;
  pointer-events: none;
  z-index: 6;
  display: grid;
  place-items: center;
}
.heal-brush-dot {
  width: 4px;
  height: 4px;
  border-radius: 50%;
  background: #c0e5ff;
  box-shadow: 0 0 0 1px #08101c;
}
.heal-spot-ring {
  position: absolute;
  transform: translate(-50%, -50%);
  border-radius: 50%;
  border: 1.5px dashed #c0e5ffdd;
  background: #c0e5ff1a;
  box-shadow: 0 0 0 1px #08101c90;
  pointer-events: none;
  z-index: 4;
}
.heal-spot-pulse {
  position: absolute;
  transform: translate(-50%, -50%);
  border-radius: 50%;
  border: 2px solid #ffffff;
  pointer-events: none;
  z-index: 5;
  animation: spot-ripple 420ms ease-out forwards;
}
@keyframes spot-ripple {
  from { opacity: 0.95; transform: translate(-50%, -50%) scale(0.75); }
  to { opacity: 0; transform: translate(-50%, -50%) scale(1.28); }
}

.stage-busy-pill {
  position: absolute;
  top: 14px;
  right: 14px;
  z-index: 7;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 6px 12px;
  border-radius: 999px;
  background: #0a1422e0;
  border: 1px solid #c0e5ff55;
  font-size: 13px;
  color: #e6f4ff;
  pointer-events: none;
}
.pulse-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--accent);
  animation: pulse 1s ease-in-out infinite;
}
@keyframes pulse {
  0%, 100% { opacity: 0.35; }
  50% { opacity: 1; }
}

.lab-canvas-footer {
  flex-shrink: 0;
  width: 100%;
  min-height: 52px;
  padding: 8px 16px;
  border-top: 1px solid var(--line);
  background: #0c1420f0;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.lab-canvas-status {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: #cbd5e1;
  min-width: 0;
  flex: 1;
}
.lab-canvas-status svg {
  color: #8ce9b5;
  flex-shrink: 0;
}
.lab-canvas-status.warn {
  color: #ffb8aa;
}
.lab-canvas-status span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.lab-canvas-tools {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
}
.tool-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  border-radius: 9px;
  border: 1px solid var(--line);
  background: #ffffff0a;
  font-size: 13px;
  color: #e2ecf7;
  white-space: nowrap;
  transition: background-color 160ms ease-out, border-color 160ms ease-out;
}
.tool-chip:hover {
  background: #ffffff18;
}
.tool-chip.active {
  background: #c0e5ff24;
  border-color: var(--accent);
  color: #ffffff;
}
.tool-toggle {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-size: 13px;
  color: #dce6f2;
  white-space: nowrap;
  cursor: pointer;
}
.split-range {
  width: 96px;
}

/* Right independently scrollable inspector drawer */
.inspector-drawer {
  min-height: 0;
  display: flex;
  flex-direction: column;
  border-radius: 20px;
  border: 1px solid var(--line);
  background: linear-gradient(155deg, #152236d9, #0e1624e8);
  overflow: hidden;
}
.drawer-head {
  flex-shrink: 0;
  padding: 16px 20px 14px;
  border-bottom: 1px solid var(--line);
}
.drawer-title-row {
  display: flex;
  align-items: center;
  gap: 9px;
  margin-bottom: 4px;
}
.accent-icon {
  color: var(--accent);
  flex-shrink: 0;
}
.drawer-head h2 {
  font-size: 17px;
  font-weight: 600;
  margin: 0;
}
.drawer-head p {
  font-size: 13px;
  color: var(--muted);
  margin: 0;
  line-height: 1.5;
}
.drawer-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
  padding: 16px 20px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.inline-consent-box {
  padding: 12px 14px;
  border-radius: 12px;
  background: #c0e5ff14;
  border: 1px solid #c0e5ff4d;
}
.control-stack {
  display: flex;
  flex-direction: column;
  gap: 18px;
}
.section-block {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.section-block + .section-block {
  padding-top: 14px;
  border-top: 1px solid #ffffff16;
}
.block-label {
  font-size: 13px;
  font-weight: 600;
  color: #e4eef9;
}
.preset-strip {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(72px, 1fr));
  gap: 4px;
  padding: 3px;
  border-radius: 11px;
  background: #0a121ec8;
  border: 1px solid var(--line);
}
.preset-strip button {
  padding: 7px 6px;
  border-radius: 8px;
  font-size: 13px;
  color: #cbd5e1;
  text-align: center;
  white-space: nowrap;
  transition: background-color 160ms ease-out, color 160ms ease-out;
}
.preset-strip button:not(:disabled):hover:not(.active) {
  background: #ffffff14;
  color: #ffffff;
}
.preset-strip button.active {
  background: var(--accent);
  color: #091a2c;
  font-weight: 600;
}

.slider-row {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 13px;
  color: #dce6f2;
}
.slider-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.val-readout {
  font-size: 13px;
  color: var(--accent);
  padding: 1px 4px;
  border-radius: 5px;
  font-variant-numeric: tabular-nums;
}
.val-readout:hover {
  background: #c0e5ff1a;
}
.slider-row input[type="range"] {
  width: 100%;
  margin: 0;
}

.style-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}
.style-grid button {
  padding: 10px 11px;
  border-radius: 11px;
  border: 1px solid var(--line);
  background: #ffffff08;
  text-align: left;
  transition: border-color 160ms ease-out, background-color 160ms ease-out;
}
.style-grid button.active {
  border-color: var(--accent);
  background: #c0e5ff1a;
}
.style-grid strong {
  display: block;
  font-size: 13px;
  font-weight: 500;
  color: #f3f7fc;
}
.style-grid small {
  display: block;
  margin-top: 3px;
  font-size: 12px;
  color: var(--muted);
}

.color-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 6px;
}
.color-grid button {
  padding: 5px 3px 6px;
  border-radius: 9px;
  border: 1px solid transparent;
  font-size: 12px;
  color: var(--muted);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 5px;
  transition: border-color 160ms ease-out, color 160ms ease-out;
}
.color-grid button.active {
  border-color: var(--accent);
  color: #ffffff;
}
.swatch {
  width: 100%;
  height: 24px;
  border-radius: 6px;
  border: 1px solid #ffffff38;
}

.tpl-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
}
.tpl-grid button {
  padding: 6px 11px;
  border-radius: 9px;
  border: 1px solid var(--line);
  background: #ffffff08;
  font-size: 13px;
  color: #dce6f2;
}
.tpl-grid button.active {
  border-color: var(--accent);
  background: #c0e5ff1f;
  color: #ffffff;
}

.custom-bg-preview {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 7px 10px;
  border-radius: 10px;
  background: #ffffff08;
  border: 1px solid var(--line);
}
.custom-bg-preview img {
  width: 40px;
  height: 40px;
  border-radius: 6px;
  object-fit: cover;
}
.custom-bg-preview span {
  font-size: 13px;
  color: var(--muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.inline-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}
.drawer-hint {
  font-size: 13px;
  line-height: 1.6;
  color: var(--muted);
  margin: 0;
}
.mt-12 {
  margin-top: 8px;
}

/* Sticky footer inside drawer */
.drawer-foot {
  flex-shrink: 0;
  padding: 12px 18px 14px;
  border-top: 1px solid var(--line);
  background: #0c1421f2;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.foot-utils {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.text-action {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 13px;
  color: var(--accent);
  padding: 2px 0;
  transition: opacity 160ms ease-out;
}
.text-action:disabled {
  opacity: 0.35;
}
.foot-buttons {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
}
.foot-apply,
.foot-save {
  min-height: 40px;
  padding: 9px 12px;
  font-size: 13px;
  gap: 6px;
  width: 100%;
}

/* Dialogs */
.dialog-copy {
  font-size: 14px;
  line-height: 1.7;
  color: #cbd5e1;
  margin: 0 0 18px;
}
.switch-actions {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.switch-actions .button {
  width: 100%;
  justify-content: center;
}
.danger-btn {
  color: #ffb8aa;
  border-color: #ffb8aa55;
}
.dialog-row {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
}

/* Tablet & Mobile responsive */
@media (max-width: 1080px) {
  .lab-stage {
    grid-template-columns: minmax(0, 1fr) 324px;
  }
  .lab-bar {
    flex-wrap: wrap;
    row-gap: 10px;
  }
  .lab-tabs {
    order: 3;
    width: 100%;
  }
}

@media (max-width: 860px) {
  .local-lab-page {
    height: auto;
    max-height: none;
    overflow: visible;
    padding: 86px 14px 40px;
    gap: 12px;
  }
  .lab-stage {
    grid-template-columns: 1fr;
    gap: 14px;
  }
  .lab-stage-left {
    position: sticky;
    top: 78px;
    z-index: 15;
    height: 44dvh;
    min-height: 290px;
    max-height: 410px;
    box-shadow: 0 12px 30px #04091288;
  }
  .lab-canvas-footer {
    flex-wrap: wrap;
    padding: 8px 12px;
    gap: 8px;
  }
  .lab-canvas-status span {
    white-space: normal;
    line-height: 1.4;
  }
  .inspector-drawer {
    overflow: visible;
  }
  .drawer-body {
    overflow: visible;
    padding: 14px 16px;
  }
  .drawer-foot {
    position: sticky;
    bottom: 0;
    z-index: 10;
    background: #0d1522;
    box-shadow: 0 -8px 24px #060b14cc;
  }
}

@media (prefers-reduced-motion: reduce) {
  .heal-spot-pulse,
  .pulse-dot {
    animation: none;
  }
}
</style>
