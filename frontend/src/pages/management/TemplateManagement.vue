<script setup>
import { ref, computed } from 'vue';
import { Search, Plus, X } from 'lucide-vue-next';
import { request, useRemote } from '../../live/api';
import PrivateImage from '../../live/PrivateImage.vue';
import { categories, MOCK } from './managementData';
import LoadState from './LoadState.vue';
import MockButton from './MockButton.vue';

const remote = useRemote('/admin/templates');
const search = ref(''), filter = ref('all'), draft = ref(null), busy = ref(false), message = ref(''), failure = ref('');
const allTemplates = computed(() => Array.isArray(remote.data) ? remote.data : []);
const templates = computed(() => allTemplates.value.filter(t => String(t.name).includes(search.value) && (filter.value === 'all' || t.category === filter.value)));
const filterCategories = computed(() => [...new Set([...Object.keys(categories), ...allTemplates.value.map(t => t.category)])]);
function newTemplate() { draft.value = { name: '', category: 'idphoto', image_path: '/images/professional-reference.png', prompt_hint: '' }; }
async function save() {
  if (busy.value || !draft.value?.name.trim()) return;
  busy.value = true; failure.value = ''; message.value = '';
  try {
    await request('/admin/templates', { method: 'POST', body: { ...draft.value, name: draft.value.name.trim() } });
    draft.value = null; message.value = '模板已保存到服务端'; await remote.reload();
  } catch (error) { failure.value = error.message || '保存失败'; }
  finally { busy.value = false; }
}
async function toggle(template) {
  if (busy.value) return;
  busy.value = true; failure.value = ''; message.value = '';
  try {
    await request(`/admin/templates/${template.id}/toggle`, { method: 'PATCH' });
    message.value = template.active ? '模板已下架' : '模板已上架'; await remote.reload();
  } catch (error) { failure.value = error.message || '操作失败'; }
  finally { busy.value = false; }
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
    <div class="management-section-heading"><h2>创建新模板</h2><button type="button" class="management-close" :disabled="busy" @click="draft = null" aria-label="关闭新增模板"><X :size="19" /></button></div>
    <div class="form-grid">
      <label class="field">模板名称<input v-model="draft.name" required maxlength="100" /></label>
      <label class="field">所属分类<select v-model="draft.category"><option v-for="(label, id) in categories" :key="id" :value="id">{{ label }}</option></select></label>
      <label class="field">封面示例<select v-model="draft.image_path">
        <option value="/images/professional-reference.png">职业形象</option><option value="/images/portrait-reference.png">自然肖像</option><option value="/images/graduation-reference.png">毕业纪念</option><option value="/images/hero-reference.png">日常头像</option>
      </select></label>
      <label class="field">风格提示<input v-model="draft.prompt_hint" /></label>
    </div>
    <p class="management-demo-note muted">上传模板图片：{{ MOCK }}。可使用已有公共封面。</p>
    <button class="button primary" :disabled="busy || !draft.name.trim()" type="submit">{{ busy ? '正在保存…' : '保存模板' }}</button>
  </form>
  <LoadState :remote="remote" />
  <template v-if="!remote.loading && !remote.error">
    <div class="management-template-grid">
      <article v-for="t in templates" :key="t.id" class="management-template-card management-glass" :class="{ 'management-hidden': !t.active }">
        <div class="management-template-image"><PrivateImage v-if="t.image_path" :src="t.image_path" :alt="t.name" /><div v-else class="management-live-image-empty">暂无封面</div><span class="badge management-status">{{ t.active ? '已上架' : '已下架' }}</span></div>
        <div class="management-template-info"><p class="eyebrow">{{ categories[t.category] || t.category }}</p><h3>{{ t.name }}</h3><div><MockButton label="编辑模板" /><button class="management-text-button" :disabled="busy" @click="toggle(t)">{{ t.active ? '下架模板' : '上架模板' }}</button></div></div>
      </article>
    </div>
    <div v-if="!templates.length" class="empty-state">没有匹配的风格模板</div>
  </template>
</template>
