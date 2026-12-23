<script setup>
import { computed, ref } from 'vue';
import { request, useRemote } from '../../live/api';
import PrivateImage from '../../live/PrivateImage.vue';
import { categories } from './managementData';
import LoadState from './LoadState.vue';

// F34 生成内容审核（成员D）
const filters = [['', '全部'], ['pending', '待审核'], ['rejected', '已驳回'], ['approved', '已通过'], ['none', '未送审']];
const status = ref('pending'), busy = ref(false), message = ref(''), failure = ref(''), notes = ref({});
const works = useRemote(() => `/admin/works?page_size=60${status.value ? '&review_status=' + status.value : ''}`);
const items = computed(() => works.data?.items || []);

async function run(task, ok) {
  if (busy.value) return;
  busy.value = true; failure.value = ''; message.value = '';
  try { await task(); message.value = ok; await works.reload(); }
  catch (error) { failure.value = error.message || '操作失败'; }
  finally { busy.value = false; }
}
const review = (work, target) => run(() => request(`/admin/works/${work.id}/review`, { method: 'PATCH', body: { status: target, note: notes.value[work.id] || '' } }), target === 'approved' ? '内容已通过' : '内容已驳回');
</script>

<template>
  <div class="toolbar management-toolbar">
    <div class="segmented"><button v-for="[code, label] in filters" :key="code" :class="{ active: status === code }" :aria-pressed="status === code" @click="status = code">{{ label }}</button></div>
    <span class="muted">共 {{ works.data?.total ?? 0 }} 条</span>
  </div>
  <p v-if="message" class="management-live-success" role="status">{{ message }}</p>
  <p v-if="failure" class="management-live-error" role="alert">{{ failure }}</p>
  <LoadState :remote="works" />
  <div v-if="!works.loading && !works.error" class="management-review-grid">
    <article v-for="work in items" :key="work.id" class="panel management-glass management-review-card">
      <PrivateImage :src="work.image_path" :alt="work.title" />
      <div>
        <span class="badge management-status">{{ work.review_status_label }}</span>
        <h2>{{ work.title }}</h2>
        <p class="muted">{{ work.username }} · {{ categories[work.category] || work.category }} · 作品 #{{ work.id }}</p>
        <p v-if="work.review_note" class="muted">审核备注：{{ work.review_note }}</p>
        <input v-model="notes[work.id]" class="management-inline-input" placeholder="审核备注（驳回必填）" aria-label="审核备注" />
        <button class="management-text-button" :disabled="busy" @click="review(work, 'approved')">通过审核</button>
        <button class="management-text-button" :disabled="busy || !notes[work.id]" @click="review(work, 'rejected')">驳回</button>
        <button class="management-text-button" :disabled="busy" @click="review(work, 'pending')">重新送审</button>
      </div>
    </article>
    <div v-if="!items.length" class="empty-state">当前筛选下没有内容</div>
  </div>
</template>
