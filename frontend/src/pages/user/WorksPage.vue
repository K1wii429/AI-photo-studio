<script setup>
import { ref, computed } from 'vue';
import { useRouter } from 'vue-router';
import { Heart } from 'lucide-vue-next';
import { request, session, useRemote, saveDownload } from '../../live/api';
import PrivateImage from '../../live/PrivateImage.vue';
import { MOCK, categoryNames, labelCategory } from './shared';
import Heading from './Heading.vue';
import Notice from './Notice.vue';
import RemoteState from './RemoteState.vue';
import AuthRequired from './AuthRequired.vue';
import Dialog from './Dialog.vue';
const remote = useRemote(() => session.loggedIn ? '/works' : null), router = useRouter();
const search = ref(''), category = ref(''), dialog = ref(null), draft = ref(''), draftCategory = ref('general'), amount = ref('19.90'), busy = ref(false), error = ref(''), message = ref('');
const all = computed(() => remote.data || []);
const works = computed(() => all.value.filter(w => w.title.includes(search.value.trim()) && (!category.value || w.category === category.value)));
function open(kind, work) { error.value = ''; message.value = ''; dialog.value = { kind, work }; draft.value = work.title; draftCategory.value = work.category || 'general'; }
async function action(run) { busy.value = true; error.value = ''; message.value = ''; try { await run(); } catch (e) { error.value = e; } finally { busy.value = false; } }
function download(work, kind) { return action(async () => { await saveDownload(work.id, kind, kind === 'share'); message.value = kind === 'share' ? '分享文件已准备' : kind === 'sheet' ? '打印排版文件已下载' : '高清文件已下载'; }); }
async function confirm() {
  await action(async () => {
    const { kind, work } = dialog.value;
    if (kind === 'rename') {
      if (!draft.value.trim()) throw new Error('作品名称不能为空或仅包含空格');
      await request('/works/' + work.id, { method: 'PUT', body: { title: draft.value.trim(), category: draftCategory.value } }); message.value = '作品资料已保存';
    } else if (kind === 'delete') { await request('/works/' + work.id, { method: 'DELETE' }); message.value = '作品已删除'; }
    else {
      const value = Number(amount.value);
      if (!Number.isFinite(value) || value < 0) throw new Error('请输入有效的模拟订单金额');
      const order = await request('/orders', { method: 'POST', body: { work_id: work.id, amount: value } }); router.push('/orders/' + order.id);
    }
    dialog.value = null; remote.reload();
  });
}
const dialogTitle = computed(() => dialog.value?.kind === 'rename' ? '修改作品资料' : dialog.value?.kind === 'delete' ? '删除这件作品？' : '创建高清作品订单');
</script>
<template>
  <AuthRequired v-if="!session.loggedIn" :ready="session.ready" />
  <main v-else class="page user-page">
    <Heading eyebrow="YOUR PERSONAL GALLERY" title="每一种你，都值得留下。">{{ all.length }} 件作品 · 你的私人影像收藏</Heading>
    <div class="toolbar"><div class="segmented"><button :class="{ active: !category }" @click="category = ''">全部作品</button><button :title="MOCK" @click="message = '收藏：' + MOCK">我的收藏 · Mock</button></div><label class="user-search">搜索作品<input v-model="search" placeholder="输入作品名称" /></label><RouterLink class="button primary" to="/studio">＋ 创作新作品</RouterLink></div>
    <label class="live-category">作品分类<select v-model="category"><option value="">全部分类</option><option v-for="(name, code) in categoryNames" :key="code" :value="code">{{ name }}</option></select></label>
    <Notice :error="error" :message="message" /><RemoteState :remote="remote" />
    <div class="user-gallery user-works-gallery"><article v-for="(w, i) in works" :key="w.id" class="photo-card user-photo" :class="{ 'user-featured': i === 0 }"><div class="user-image"><PrivateImage :src="w.image_path" :alt="w.title" /><button class="user-heart" :aria-label="'收藏' + w.title + '，' + MOCK" :title="MOCK" @click="message = '收藏：' + MOCK"><Heart :size="20" /></button><span class="user-image-tag">{{ labelCategory(w.category) }} / #{{ w.id }}{{ w.source_work_id ? ' · 编辑版本' : '' }}</span></div><div class="user-work-bottom"><h2>{{ w.title }}</h2><div class="row-actions"><RouterLink class="button secondary" :to="'/editor/' + w.id">编辑</RouterLink><button :disabled="busy" class="button secondary" @click="download(w)">下载高清</button><button :disabled="busy" class="button primary" @click="open('order', w)">订购高清版</button><button :disabled="busy" class="button secondary" @click="download(w, 'share')">分享</button><button v-if="w.category === 'idphoto'" :disabled="busy" class="button secondary" @click="download(w, 'sheet')">打印排版</button></div><div class="user-minor"><button :disabled="busy" @click="open('rename', w)">重命名 / 分类</button><button :disabled="busy" @click="open('delete', w)">删除作品</button></div></div></article></div>
    <div v-if="!remote.loading && !remote.error && !works.length" class="empty-state"><h2>这里还没有作品</h2><p>完成创作后，保存的作品会出现在这里。</p><RouterLink to="/studio" class="button primary">开始创作</RouterLink></div>
    <Dialog v-if="dialog" :title="dialogTitle" @close="!busy && (dialog = null)"><form @submit.prevent="confirm"><template v-if="dialog.kind === 'rename'"><label class="field">作品名称<input v-model="draft" maxlength="100" required /></label><label class="field">分类<select v-model="draftCategory"><option v-for="(name, code) in categoryNames" :key="code" :value="code">{{ name }}</option></select></label></template><p v-else-if="dialog.kind === 'delete'" class="muted">将删除「{{ dialog.work.title }}」。关联订单的作品无法删除。</p><template v-else><p class="notice">支付：{{ MOCK }}。此处创建真实订单记录，尚未接入支付平台，不会扣款。</p><label class="field">模拟订单金额（元）<input v-model="amount" type="number" min="0" step="0.01" required /></label></template><Notice :error="error" /><div class="row-actions"><button type="button" class="button secondary" :disabled="busy" @click="dialog = null">取消</button><button :disabled="busy" class="button" :class="dialog.kind === 'delete' ? 'danger' : 'primary'" type="submit">{{ busy ? '处理中…' : dialog.kind === 'rename' ? '保存资料' : dialog.kind === 'delete' ? '确认删除' : '创建订单' }}</button></div></form></Dialog>
  </main>
</template>
<style scoped>
.user-heart { display: grid; place-items: center; }
</style>
