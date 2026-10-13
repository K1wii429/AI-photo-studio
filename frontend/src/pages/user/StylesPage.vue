<script setup>
import { ref, computed } from 'vue';
import { useRouter } from 'vue-router';
import { useRemote } from '../../live/api';
import { categoryNames, labelCategory } from './shared';
import Heading from './Heading.vue';
import RemoteState from './RemoteState.vue';
import Dialog from './Dialog.vue';
import {selectStyles} from '../../lib/styleCatalog';
const remote = useRemote('/templates'), router = useRouter();
const category = ref(''), search = ref(''), preview = ref(null), expanded = ref(false);
const categories = [['', '全部'], ...Object.entries(categoryNames)];
const scoped = computed(() => (remote.data || []).filter(t => !category.value || t.category === category.value));
const items = computed(() => selectStyles(remote.data || [],category.value,expanded.value,search.value));
const create = id => router.push('/studio?template=' + id);
</script>
<template>
  <main class="page user-page">
    <Heading eyebrow="THE STYLE COLLECTION" title="找到你的另一面。">中国职场、校园纪念、城市日常与新中式写真。挑选适合你的场景。</Heading>
    <div class="toolbar"><div class="segmented"><button v-for="[code, name] in categories" :key="code" :class="{ active: category === code }" :aria-pressed="category === code" @click="category = code; expanded = false">{{ name }}</button></div><label class="user-search">搜索风格<input v-model="search" placeholder="自然光、职业照…" /></label></div>
    <p class="muted">精选风格优先展示。所有新参考人物均为 AI 生成的虚构成年人。</p>
    <RemoteState :remote="remote" />
    <div class="user-gallery"><article v-for="(t, i) in items" :key="t.id" class="photo-card user-photo" :class="{ 'user-featured': i === 0 }"><button class="user-image" :aria-label="'预览' + t.name" @click="preview = t"><img v-if="t.image_path" :src="t.image_path" :alt="t.name" /><div v-else class="live-image-placeholder">暂无风格预览</div><span class="user-image-tag">{{ labelCategory(t.category) }}</span></button><div class="user-card-bottom"><div><span class="muted">{{ labelCategory(t.category) }}</span><h2>{{ t.name }}</h2></div><button class="button secondary" @click="create(t.id)">使用风格 ↗</button></div></article></div>
    <button v-if="!search && (scoped.length > items.length || expanded)" class="button secondary style-expand" @click="expanded = !expanded">{{ expanded ? '收起历史参考素材' : '查看更多参考素材（'+(scoped.length-items.length)+'）' }}</button>
    <div v-if="!remote.loading && !remote.error && !items.length" class="empty-state"><h2>还没有匹配的风格</h2><button class="button secondary" @click="search = ''; category = ''">清除筛选</button></div>
    <Dialog v-if="preview" :title="preview.name" @close="preview = null"><div class="user-preview"><img v-if="preview.image_path" :src="preview.image_path" :alt="preview.name" /><div v-else class="live-image-placeholder">暂无风格预览</div><div><p class="eyebrow">{{ labelCategory(preview.category) }}</p><h2>从这束光，开始。</h2><p class="muted">效果仅供参考。在创作室上传照片后，可调整你的创作选项。</p><button class="button primary" @click="create(preview.id)">用这个风格创作 ↗</button></div></div></Dialog>
  </main>
</template>
