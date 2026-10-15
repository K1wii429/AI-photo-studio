<script setup>
import { ref, computed } from 'vue';
import { useRouter } from 'vue-router';
import { useRemote } from '../../live/api';
import { labelCategory } from './shared';
import Heading from './Heading.vue';
import RemoteState from './RemoteState.vue';
import Dialog from './Dialog.vue';
import {galleryCategories, selectGalleryStyles, styleDestination} from '../../lib/styleCatalog';
const remote = useRemote('/templates'), router = useRouter();
const category = ref(''), search = ref(''), preview = ref(null);
const categories = [['', '全部风格'], ...galleryCategories];
const items = computed(() => selectGalleryStyles(remote.data || [],category.value,search.value));
const create = template => router.push(styleDestination(template));
</script>
<template>
  <main class="page user-page">
    <Heading eyebrow="THE STYLE COLLECTION" title="找到你的另一面。">从证件照到成长纪念，探索中国职场、校园与日常生活中的不同表达。</Heading>
    <div class="toolbar"><div class="segmented"><button v-for="[code, name] in categories" :key="code" :class="{ active: category === code }" :aria-pressed="category === code" @click="category = code">{{ name }}</button></div><label class="user-search">搜索风格<input v-model="search" placeholder="自然光、职业照…" /></label></div>
    <p class="muted">每张参考图只归属一个分类。证件照参考进入独立制作页；儿童照单独成组。参考人物均为 AI 生成的虚构人物。</p>
    <p v-if="category === 'children'" class="notice">为孩子保留自然的年龄特征。请由监护人或获监护人授权者上传与创作。</p>
    <RouterLink to="/id-photo" class="button secondary">制作证件照 ↗</RouterLink>
    <RemoteState :remote="remote" />
    <p class="muted" aria-live="polite">{{ items.length }} 张参考 · {{ category ? labelCategory(category) : '全部分类' }}</p>
    <div class="user-gallery style-gallery"><article v-for="t in items" :key="t.id" class="photo-card user-photo"><button class="user-image" :aria-label="'预览' + t.name" @click="preview = t"><img v-if="t.image_path" :src="t.image_path" :alt="t.name" loading="lazy" decoding="async" /><div v-else class="live-image-placeholder">暂无风格预览</div><span class="user-image-tag">{{ labelCategory(t.category) }}</span></button><div class="user-card-bottom"><div><span class="muted">{{ labelCategory(t.category) }}</span><h2>{{ t.name }}</h2></div><button class="button secondary" @click="create(t)">{{ t.category === 'idphoto' ? '制作证件照' : '使用风格' }} ↗</button></div></article></div>
    <div v-if="!remote.loading && !remote.error && !items.length" class="empty-state"><h2>还没有匹配的风格</h2><button class="button secondary" @click="search = ''; category = ''">清除筛选</button></div>
    <Dialog v-if="preview" :title="preview.name" @close="preview = null"><div class="user-preview"><img v-if="preview.image_path" :src="preview.image_path" :alt="preview.name" /><div v-else class="live-image-placeholder">暂无风格预览</div><div><p class="eyebrow">{{ labelCategory(preview.category) }}</p><h2>从这束光，开始。</h2><p class="muted">{{ preview.category === 'idphoto' ? '参考服装与底色，在独立证件照页面选择规格并上传自己的照片。' : '效果仅供参考。在创作室上传照片后，可调整你的创作选项。' }}</p><button class="button primary" @click="create(preview)">{{ preview.category === 'idphoto' ? '前往证件照制作' : '用这个风格创作' }} ↗</button></div></div></Dialog>
  </main>
</template>
