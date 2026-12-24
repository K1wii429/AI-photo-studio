<script setup>
import { ref, computed, watch, onBeforeUnmount } from 'vue';
import { useRouter } from 'vue-router';
import { request, session, useRemote, saveDownload } from '../../live/api';
import PrivateImage from '../../live/PrivateImage.vue';
import { categoryNames, labelCategory, money } from './shared';
import Heading from './Heading.vue';
import Notice from './Notice.vue';
import RemoteState from './RemoteState.vue';
import AuthRequired from './AuthRequired.vue';
import Dialog from './Dialog.vue';

const remote = useRemote(() => session.loggedIn ? '/works' : null);
const coupons = useRemote('/orders/coupons');
const router = useRouter();
const search = ref(''), category = ref(''), dialog = ref(null);
const draft = ref(''), draftCategory = ref('general');
const quantity = ref(1), couponCode = ref(''), quote = ref(null), quoteError = ref('');
const busy = ref(false), error = ref(''), message = ref('');
const all = computed(() => remote.data || []);
const detailController = new AbortController();
let alive = true;
onBeforeUnmount(() => { alive = false; detailController.abort(); });

const works = computed(() => all.value.filter(w => w.title.includes(search.value.trim()) && (!category.value || w.category === category.value)));

async function refreshQuote() {
  if (!dialog.value || dialog.value.kind !== 'order') return;
  quoteError.value = '';
  try {
    quote.value = await request('/orders/quote', {
      method: 'POST',
      body: { work_id: dialog.value.work.id, quantity: Number(quantity.value) || 1, coupon_code: couponCode.value.trim() },
    });
  } catch (e) {
    quoteError.value = e.message || '价格试算失败';
  }
}

watch([quantity, couponCode], () => {
  if (dialog.value?.kind === 'order') refreshQuote();
});

function open(kind, work) {
  error.value = ''; message.value = ''; quoteError.value = ''; quote.value = null;
  dialog.value = { kind, work };
  draft.value = work.title;
  draftCategory.value = work.category || 'general';
  if (kind === 'order') {
    quantity.value = 1;
    couponCode.value = '';
    refreshQuote();
  }
}
async function showDetail(work) {
  if (busy.value) return;
  busy.value = true; error.value = ''; message.value = '';
  try {
    const latest = await request('/works/' + work.id, { signal: detailController.signal });
    if (alive) open('detail', latest);
  } catch (e) { if (alive && e.name !== 'AbortError') error.value = e; }
  finally { if (alive) busy.value = false; }
}
function displayDate(value) {
  if (!value) return '暂无记录';
  const parsed = new Date(/(?:Z|[+-]\d{2}:\d{2})$/.test(value) ? value : value + 'Z');
  return Number.isNaN(parsed.getTime()) ? '暂无记录' : parsed.toLocaleString('zh-CN', { hour12: false });
}
async function action(run) { busy.value = true; error.value = ''; message.value = ''; try { await run(); } catch (e) { error.value = e; } finally { busy.value = false; } }
function download(work, kind) { return action(async () => { await saveDownload(work.id, kind, kind === 'share'); message.value = kind === 'share' ? '分享文件已准备' : kind === 'sheet' ? '打印排版文件已下载' : '高清文件已下载'; }); }
async function confirm() {
  await action(async () => {
    const { kind, work } = dialog.value;
    if (kind === 'rename') {
      if (!draft.value.trim()) throw new Error('作品名称不能为空或仅包含空格');
      await request('/works/' + work.id, { method: 'PUT', body: { title: draft.value.trim(), category: draftCategory.value } });
      message.value = '作品资料已保存';
    } else if (kind === 'delete') {
      await request('/works/' + work.id, { method: 'DELETE' });
      message.value = '作品已删除';
    } else {
      const order = await request('/orders', {
        method: 'POST',
        body: { work_id: work.id, quantity: Number(quantity.value) || 1, coupon_code: couponCode.value.trim() },
      });
      router.push('/orders/' + order.id);
    }
    dialog.value = null; remote.reload();
  });
}
const dialogTitle = computed(() => dialog.value?.kind === 'detail' ? '作品详情' : dialog.value?.kind === 'rename' ? '修改作品资料' : dialog.value?.kind === 'delete' ? '删除这件作品？' : '创建高清作品订单');
</script>
<template>
  <AuthRequired v-if="!session.loggedIn" :ready="session.ready" />
  <main v-else class="page user-page">
    <Heading eyebrow="YOUR PERSONAL GALLERY" title="每一种你，都值得留下。">{{ all.length }} 件作品 · 你的私人影像收藏</Heading>
    <div class="toolbar">
      <div class="segmented">
        <button :class="{ active: !category }" @click="category = ''">全部作品</button>
        <button :class="{ active: category === 'idphoto' }" @click="category = 'idphoto'">证件照</button>
        <button :class="{ active: category === 'professional' }" @click="category = 'professional'">职业照</button>
        <button :class="{ active: category === 'portrait' }" @click="category = 'portrait'">写真</button>
      </div>
      <label class="user-search">搜索作品<input v-model="search" placeholder="输入作品名称" /></label>
      <RouterLink class="button primary" to="/studio">＋ 创作新作品</RouterLink>
    </div>
    <label class="live-category">作品分类<select v-model="category"><option value="">全部分类</option><option v-for="(name, code) in categoryNames" :key="code" :value="code">{{ name }}</option></select></label>
    <Notice :error="error" :message="message" /><RemoteState :remote="remote" />
    <div class="user-gallery user-works-gallery">
      <article v-for="(w, i) in works" :key="w.id" class="photo-card user-photo" :class="{ 'user-featured': i === 0 }">
        <div class="user-image">
          <PrivateImage :src="w.image_path" :alt="w.title" />
          <span class="user-image-tag">{{ labelCategory(w.category) }} / #{{ w.id }}{{ w.source_work_id ? ' · 编辑版本' : '' }}</span>
        </div>
        <div class="user-work-bottom">
          <h2>{{ w.title }}</h2>
          <div class="row-actions">
            <button :disabled="busy" class="button secondary" @click="showDetail(w)">查看详情</button>
            <RouterLink class="button secondary" :to="'/editor/' + w.id">编辑</RouterLink>
            <button :disabled="busy" class="button secondary" @click="download(w)">下载高清</button>
            <button :disabled="busy" class="button primary" @click="open('order', w)">订购高清版</button>
            <button :disabled="busy" class="button secondary" @click="download(w, 'share')">分享</button>
            <button v-if="w.category === 'idphoto'" :disabled="busy" class="button secondary" @click="download(w, 'sheet')">打印排版</button>
          </div>
          <div class="user-minor">
            <button :disabled="busy" @click="open('rename', w)">重命名 / 分类</button>
            <button :disabled="busy" @click="open('delete', w)">删除作品</button>
          </div>
        </div>
      </article>
    </div>
    <div v-if="!remote.loading && !remote.error && !works.length" class="empty-state"><h2>这里还没有作品</h2><p>完成创作后，保存的作品会出现在这里。</p><RouterLink to="/studio" class="button primary">开始创作</RouterLink></div>
    <Dialog v-if="dialog" :title="dialogTitle" @close="!busy && (dialog = null)">
      <div v-if="dialog.kind === 'detail'" class="work-detail">
        <div class="work-detail-image"><PrivateImage :src="dialog.work.image_path" :alt="dialog.work.title" /></div>
        <h3>{{ dialog.work.title }}</h3>
        <dl>
          <div><dt>作品编号</dt><dd>#{{ dialog.work.id }}</dd></div>
          <div><dt>作品分类</dt><dd>{{ labelCategory(dialog.work.category) }}</dd></div>
          <div><dt>创建时间</dt><dd>{{ displayDate(dialog.work.created_at) }}</dd></div>
          <div><dt>选中方案</dt><dd>{{ dialog.work.result_index + 1 }}</dd></div>
          <div><dt>版本来源</dt><dd>{{ dialog.work.source_work_id ? '作品 #' + dialog.work.source_work_id : '原始作品' }}</dd></div>
        </dl>
        <div class="row-actions"><RouterLink class="button primary" :to="'/editor/' + dialog.work.id">继续编辑</RouterLink><button class="button secondary" :disabled="busy" @click="download(dialog.work)">下载高清</button></div>
        <Notice :error="error" :message="message" />
      </div>
      <form v-else @submit.prevent="confirm">
        <template v-if="dialog.kind === 'rename'">
          <label class="field">作品名称<input v-model="draft" maxlength="100" required /></label>
          <label class="field">分类<select v-model="draftCategory"><option v-for="(name, code) in categoryNames" :key="code" :value="code">{{ name }}</option></select></label>
        </template>
        <p v-else-if="dialog.kind === 'delete'" class="muted">将删除「{{ dialog.work.title }}」。关联订单的作品无法删除。</p>
        <template v-else>
          <p class="notice">服务端实时计价，3 份及以上自动享 9 折；首期使用模拟支付通道，不会真实扣款。</p>
          <label class="field">购买份数<input v-model.number="quantity" type="number" min="1" max="99" required /></label>
          <label class="field">优惠码（选填）<input v-model="couponCode" placeholder="例如 WELCOME10 / STUDIO85" maxlength="40" /></label>
          <div v-if="(coupons.data || []).length" class="coupon-chips">
            <button v-for="c in coupons.data" :key="c.code" type="button" class="chip" @click="couponCode = c.code">{{ c.code }} · {{ c.name }}</button>
          </div>
          <p v-if="quoteError" class="notice live-error">{{ quoteError }}</p>
          <div v-else-if="quote" class="quote-box">
            <div><span>原价（¥{{ money(quote.unit_price) }} × {{ quote.quantity }}）</span><span>¥{{ money(quote.original_amount) }}</span></div>
            <div v-if="quote.discount_amount > 0" class="quote-discount"><span>{{ quote.discount_detail || '优惠活动' }}</span><span>-¥{{ money(quote.discount_amount) }}</span></div>
            <div class="quote-total"><strong>实付金额</strong><strong>¥{{ money(quote.final_amount) }}</strong></div>
          </div>
        </template>
        <Notice :error="error" />
        <div class="row-actions">
          <button type="button" class="button secondary" :disabled="busy" @click="dialog = null">取消</button>
          <button :disabled="busy || (dialog.kind === 'order' && !!quoteError)" class="button" :class="dialog.kind === 'delete' ? 'danger' : 'primary'" type="submit">{{ busy ? '处理中…' : dialog.kind === 'rename' ? '保存资料' : dialog.kind === 'delete' ? '确认删除' : '创建订单' }}</button>
        </div>
      </form>
    </Dialog>
  </main>
</template>
<style scoped>
.work-detail { display: grid; gap: 20px; }
.work-detail-image { height: min(38vh, 340px); display: grid; place-items: center; background: rgba(255,255,255,.035); border: 1px solid rgba(255,255,255,.1); border-radius: 14px; overflow: hidden; }
.work-detail-image :deep(img) { width: 100%; height: 100%; max-height: min(38vh, 340px); object-fit: contain; }
.work-detail h3 { margin: 0; overflow-wrap: anywhere; }
.work-detail dl { margin: 0; display: grid; gap: 12px; }
.work-detail dl > div { display: flex; gap: 20px; justify-content: space-between; }
.work-detail dt { opacity: .6; flex-shrink: 0; }
.work-detail dd { margin: 0; text-align: right; overflow-wrap: anywhere; }
.coupon-chips { display: flex; flex-wrap: wrap; gap: 8px; margin: 10px 0 14px; }
.chip { padding: 6px 12px; border-radius: 999px; border: 1px solid rgba(232, 197, 145, 0.42); background: var(--accent-warm-soft); color: var(--accent-warm); font-size: 12px; }
.quote-box { margin: 14px 0; padding: 12px 14px; border-radius: 12px; background: #ffffff08; border: 1px solid #ffffff20; display: grid; gap: 8px; font-size: 13px; }
.quote-box > div { display: flex; justify-content: space-between; gap: 12px; }
.quote-discount { color: var(--accent-warm); }
.quote-total { border-top: 1px solid #ffffff20; padding-top: 8px; font-size: 15px; }
</style>
