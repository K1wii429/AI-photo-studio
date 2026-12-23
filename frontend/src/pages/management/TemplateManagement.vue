<script setup>
import { computed, ref } from 'vue';
import { Search, Plus, X } from 'lucide-vue-next';
import { request, useRemote } from '../../live/api';
import PrivateImage from '../../live/PrivateImage.vue';
import { categories } from './managementData';
import LoadState from './LoadState.vue';

// F32 模板与内容管理：新增、编辑、上架/下架、删除、图片上传全部走真实接口
const remote = useRemote('/admin/templates');
const search = ref(''), filter = ref('all'), draft = ref(null), busy = ref(false), message = ref(''), failure = ref('');
const allTemplates = computed(() => Array.isArray(remote.data) ? remote.data : []);
const templates = computed(() => allTemplates.value.filter(t => String(t.name).includes(search.value) && (filter.value === 'all' || t.category === filter.value)));
const filterCategories = computed(() => [...new Set([...Object.keys(categories), ...allTemplates.value.map(t => t.category)])]);

function newTemplate() {
  draft.value = { id: null, name: '', category: 'idphoto', image_path: '/images/professional-reference.png', prompt_hint: '', description: '', is_background: false, sort_order: 0 };
}
function editTemplate(template) {
  draft.value = { id: template.id, name: template.name, category: template.category, image_path: template.image_path, prompt_hint: template.prompt_hint, description: template.description || '', is_background: template.is_background, sort_order: template.sort_order || 0 };
}
async function run(task, ok) {
  if (busy.value) return;
  busy.value = true; failure.value = ''; message.value = '';
  try { await task(); message.value = ok; await remote.reload(); }
  catch (error) { failure.value = error.message || '操作失败'; }
  finally { busy.value = false; }
}
function save() {
  if (!draft.value?.name.trim()) return;
  const { id, ...body } = draft.value;
  const payload = { ...body, name: body.name.trim() };
  const finish = () => { draft.value = null; };
  return run(async () => { await request(id ? `/admin/templates/${id}` : '/admin/templates', { method: id ? 'PATCH' : 'POST', body: payload }); finish(); }, id ? '模板已更新' : '模板已保存到服务端');
}
const toggle = template => run(() => request(`/admin/templates/${template.id}/toggle`, { method: 'PATCH' }), template.active ? '模板已下架' : '模板已上架');
const remove = template => run(() => request(`/admin/templates/${template.id}`, { method: 'DELETE' }), `模板「${template.name}」已删除`);
function upload(template, event) {
  const file = event.target.files?.[0];
  if (!file) return;
  const body = new FormData();
  body.append('file', file);
  return run(() => request(`/admin/templates/${template.id}/image`, { method: 'POST', body }), '封面已上传').finally(() => { event.target.value = ''; });
}
</script>

<template>
  <div class="toolbar management-toolbar">
    <label class="management-search"><Search :size="17" /><input v-model="search" placeholder="搜索模板名称" aria-label="搜索模板" /></label>
    <select v-model="filter" aria-label="模板分类"><option value="all">全部</option><option v-for="category in filterCategories" :key="category" :value="category">{{ categories[category] || category }}</option></select>
    <button class="button primary" :disabled="busy" @click="newTemplate"><Plus :size="17" />新增模板</button>
  </div>
  <p v-if="message" class="management-live-success" role="status">{{ message }}</p>
  <p v-if="failure" class="management-live-error" role="alert">{{ failure }}</p>
  <form v-if="draft" class="panel management-glass management-template-form" @submit.prevent="save">
    <div class="management-section-heading"><h2>{{ draft.id ? '编辑模板 #' + draft.id : '创建新模板' }}</h2><button type="button" class="management-close" :disabled="busy" @click="draft = null" aria-label="关闭模板表单"><X :size="19" /></button></div>
    <div class="form-grid">
      <label class="field">模板名称<input v-model="draft.name" required maxlength="100" /></label>
      <label class="field">所属分类<select v-model="draft.category"><option v-for="(label, id) in categories" :key="id" :value="id">{{ label }}</option></select></label>
      <label class="field">封面示例<select v-model="draft.image_path">
        <option value="/images/professional-reference.png">职业形象</option><option value="/images/portrait-reference.png">自然肖像</option><option value="/images/graduation-reference.png">毕业纪念</option><option value="/images/hero-reference.png">日常头像</option>
      </select></label>
      <label class="field">风格提示<input v-model="draft.prompt_hint" /></label>
      <label class="field">内容说明<input v-model="draft.description" maxlength="1000" /></label>
      <label class="field">排序权重<input v-model.number="draft.sort_order" type="number" min="-9999" max="9999" /></label>
    </div>
    <label class="management-check"><input v-model="draft.is_background" type="checkbox" /><span>同时作为背景素材（供换背景使用）</span></label>
    <p class="management-demo-note muted">封面如需自定义，保存后在模板卡片上使用「上传封面」；上传的图片随模板上架后才对用户端可见。</p>
    <button class="button primary" :disabled="busy || !draft.name.trim()" type="submit">{{ busy ? '正在保存…' : draft.id ? '保存修改' : '保存模板' }}</button>
  </form>
  <LoadState :remote="remote" />
  <template v-if="!remote.loading && !remote.error">
    <div class="management-template-grid">
      <article v-for="t in templates" :key="t.id" class="management-template-card management-glass" :class="{ 'management-hidden': !t.active }">
        <div class="management-template-image"><PrivateImage v-if="t.image_path" :src="t.image_path" :alt="t.name" /><div v-else class="management-live-image-empty">暂无封面</div><span class="badge management-status">{{ t.active ? '已上架' : '已下架' }}</span></div>
        <div class="management-template-info">
          <p class="eyebrow">{{ categories[t.category] || t.category }}{{ t.is_background ? ' · 背景素材' : '' }}</p>
          <h3>{{ t.name }}</h3>
          <p v-if="t.description" class="muted">{{ t.description }}</p>
          <div>
            <button class="management-text-button" :disabled="busy" @click="editTemplate(t)">编辑模板</button>
            <button class="management-text-button" :disabled="busy" @click="toggle(t)">{{ t.active ? '下架模板' : '上架模板' }}</button>
            <label class="management-text-button management-upload">上传封面<input type="file" accept="image/jpeg,image/png,image/webp" :disabled="busy" @change="upload(t, $event)" /></label>
            <button class="management-text-button" :disabled="busy" @click="remove(t)">删除模板</button>
          </div>
        </div>
      </article>
    </div>
    <div v-if="!templates.length" class="empty-state">没有匹配的风格模板</div>
    <p class="management-demo-note muted">已被生成任务引用的模板不能删除，只能下架；这样历史任务仍能追溯到当时的模板。</p>
  </template>
</template>
