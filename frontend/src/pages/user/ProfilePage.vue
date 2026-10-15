<script setup>
import { ref, reactive, computed, watch, onBeforeUnmount } from 'vue';
import { useRouter } from 'vue-router';
import { session, useRemote, request, refreshSession, logout } from '../../live/api';
import PrivateImage from '../../live/PrivateImage.vue';
import { categoryNames } from './shared';
import Heading from './Heading.vue';
import Notice from './Notice.vue';
import AuthRequired from './AuthRequired.vue';
import RemoteState from './RemoteState.vue';
const router = useRouter(), works = useRemote(() => session.loggedIn ? '/works' : null), orders = useRemote(() => session.loggedIn ? '/orders' : null);
const defaults = { route: 'cloud', category: 'general', spec: 'one_inch' };
const specs = { one_inch: '一寸 · 25 × 35 mm', two_inch: '二寸 · 35 × 49 mm', small_two_inch: '小二寸 · 33 × 48 mm', avatar: '方形头像', portrait: '竖版肖像' };
const categories = Object.entries(categoryNames).filter(([value]) => value !== 'background');
const draft = reactive({ display_name: '', email: '', phone: '', creation_preferences: { ...defaults } });
const availableSpecs = computed(() => Object.entries(specs).filter(([value]) => draft.creation_preferences.category !== 'idphoto' || ['one_inch', 'two_inch', 'small_two_inch'].includes(value)));
watch(() => draft.creation_preferences.category, category => {
  if (category === 'idphoto' && !['one_inch', 'two_inch', 'small_two_inch'].includes(draft.creation_preferences.spec)) draft.creation_preferences.spec = 'one_inch';
});
const busy = ref(false), uploading = ref(false), recovering = ref(false), error = ref(''), message = ref(''), avatarError = ref(''), avatarMessage = ref('');
let controller;
watch([() => session.user?.id, () => session.user?.display_name, () => session.user?.email, () => session.user?.phone, () => JSON.stringify(session.user?.creation_preferences)], () => {
  const value = session.user;
  Object.assign(draft, { display_name: value?.display_name || '', email: value?.email || '', phone: value?.phone || '', creation_preferences: { ...defaults, ...value?.creation_preferences } });
}, { immediate: true });
watch(() => session.revision, () => { controller?.abort(); busy.value = false; uploading.value = false; error.value = ''; message.value = ''; avatarError.value = ''; avatarMessage.value = ''; }, { flush: 'sync' });
onBeforeUnmount(() => controller?.abort());
const user = computed(() => session.user || {}), name = computed(() => user.value.display_name || user.value.username || '你');
async function save() {
  if (busy.value || uploading.value) return;
  busy.value = true; error.value = ''; message.value = '';
  controller?.abort(); controller = new AbortController(); const active = controller, revision = session.revision;
  try {
    const updated = await request('/users/me', { method: 'PUT', signal: active.signal, body: { display_name: draft.display_name.trim(), email: draft.email.trim(), phone: draft.phone.trim(), creation_preferences: { ...draft.creation_preferences } } });
    if (!active.signal.aborted && revision === session.revision) { session.user = updated; message.value = '个人资料与常用制作偏好已保存'; }
  } catch (e) { if (!active.signal.aborted && revision === session.revision) error.value = e; }
  finally { if (!active.signal.aborted && revision === session.revision) busy.value = false; }
}
async function uploadAvatar(event) {
  const file = event.target.files?.[0]; event.target.value = '';
  if (!file || busy.value || uploading.value) return;
  avatarError.value = ''; avatarMessage.value = '';
  if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) { avatarError.value = '头像请选择 JPG、PNG 或 WebP 图片'; return; }
  if (file.size > 10 * 1024 * 1024) { avatarError.value = '头像图片不能超过 10 MB'; return; }
  uploading.value = true;
  controller?.abort(); controller = new AbortController(); const active = controller, revision = session.revision;
  const body = new FormData(); body.append('file', file);
  try {
    const updated = await request('/users/me/avatar', { method: 'POST', body, signal: active.signal });
    if (!active.signal.aborted && revision === session.revision) { session.user = updated; avatarMessage.value = '头像已更新'; }
  } catch (e) { if (!active.signal.aborted && revision === session.revision) avatarError.value = e; }
  finally { if (!active.signal.aborted && revision === session.revision) uploading.value = false; }
}
async function recover() { if (recovering.value) return; recovering.value = true; try { await refreshSession(); } catch (e) { error.value = e; } finally { recovering.value = false; } }
function signOut() { logout(); router.push('/'); }
</script>
<template>
  <template v-if="!session.loggedIn"><AuthRequired :ready="session.ready" /><section v-if="session.error" class="page user-session-error"><Notice :error="session.error" /><button class="button secondary" :disabled="recovering" @click="recover">{{ recovering ? '正在重试…' : '重试恢复登录' }}</button></section></template>
  <main v-else class="page user-page">
    <Heading eyebrow="A LITTLE ABOUT YOU" :title="'你好，' + name + '。'">让每一次创作，都更贴近自己。</Heading>
    <div class="user-profile-grid">
      <aside class="panel user-identity">
        <PrivateImage v-if="user.avatar_path" class="user-avatar user-avatar-photo" :src="user.avatar_path" :alt="name + '的头像'" /><span v-else class="user-avatar">{{ name.slice(0, 1) }}</span>
        <label class="button secondary user-avatar-picker" :class="{ 'is-busy': busy || uploading }">{{ uploading ? '正在上传…' : '更换头像' }}<input type="file" accept="image/jpeg,image/png,image/webp" :disabled="busy || uploading" aria-label="选择头像图片" @change="uploadAvatar" /></label><p class="muted user-avatar-hint">JPG / PNG / WebP · 10 MB 以内<br />图片居中裁切为方形头像</p><Notice :error="avatarError" :message="avatarMessage" />
        <h2>{{ name }}</h2><span class="badge">{{ user.role === 'admin' ? '管理员' : user.role === 'staff' ? '工作人员' : '已登录' }}</span><p class="muted user-contact-value">{{ user.email || user.phone || user.username }}</p>
        <div class="user-stats"><RouterLink to="/works"><strong>{{ works.data?.length ?? '—' }}</strong><span>我的作品</span></RouterLink><RouterLink to="/orders"><strong>{{ orders.data?.length ?? '—' }}</strong><span>我的订单</span></RouterLink></div><RemoteState :remote="works" /><RemoteState :remote="orders" /><button class="button secondary" @click="signOut">退出登录</button>
      </aside>
      <form class="user-settings" :aria-busy="busy || uploading" @submit.prevent="save">
        <section class="panel user-section"><p class="eyebrow">PERSONAL INFO</p><h2>个人资料</h2><div class="form-grid"><label class="field">用户名<input :value="user.username || ''" readonly autocomplete="username" /></label><label class="field">昵称<input v-model="draft.display_name" :disabled="busy || uploading" maxlength="50" autocomplete="nickname" placeholder="怎么称呼你" /></label><label class="field">邮箱<input v-model="draft.email" :disabled="busy || uploading" type="email" maxlength="120" autocomplete="email" placeholder="选填，可用于登录" /></label><label class="field">手机号<input v-model="draft.phone" :disabled="busy || uploading" type="tel" maxlength="24" pattern="\+?[0-9][0-9 \-]{5,19}|^$" autocomplete="tel" placeholder="选填，可用于登录" /></label></div><p class="muted">邮箱与手机号保存后可用于密码登录，请填写你本人使用的联系方式。</p></section>
        <section class="panel user-section"><p class="eyebrow">YOUR CREATION DEFAULTS</p><h2>常用制作偏好</h2><p class="muted">新建创作会使用这些默认选项；每次创作仍可调整。</p><div class="form-grid"><label class="field">常用照片类型<select v-model="draft.creation_preferences.category" :disabled="busy || uploading"><option v-for="[value, label] in categories" :key="value" :value="value">{{ label }}</option></select></label><label class="field">默认处理路线<select v-model="draft.creation_preferences.route" :disabled="busy || uploading"><option value="cloud">云端处理</option><option value="local">本地处理</option></select></label><label class="field">常用照片规格<select v-model="draft.creation_preferences.spec" :disabled="busy || uploading"><option v-for="[value, label] in availableSpecs" :key="value" :value="value">{{ label }}</option></select></label></div><p class="notice">照片上云前会单独征求授权。个人照片与作品通过登录账号访问。</p><RouterLink class="user-privacy" to="/help?topic=privacy">了解照片与隐私说明 ↗</RouterLink><Notice :error="error" :message="message" /><div class="row-actions"><button class="button primary" type="submit" :disabled="busy || uploading">{{ busy ? '保存中…' : '保存资料与偏好' }}</button><RouterLink class="button secondary" to="/studio">开始创作 ↗</RouterLink></div></section>
      </form>
    </div>
  </main>
</template>
<style scoped>
.user-avatar-photo{object-fit:cover;overflow:hidden}.user-avatar-picker{position:relative;cursor:pointer;font-size:12px}.user-avatar-picker input{position:absolute;inset:0;opacity:0;width:100%;cursor:pointer}.user-avatar-picker.is-busy{opacity:.6;cursor:wait}.user-identity .user-avatar-hint{font-size:11px;line-height:1.8;margin:14px 0 24px}.user-contact-value{overflow-wrap:anywhere}.user-section>.muted{line-height:1.8;font-size:13px}.user-session-error{padding-top:0}
</style>
