<script setup>
import { ref, reactive, computed, watch } from 'vue';
import { useRouter } from 'vue-router';
import { session, useRemote, request, refreshSession, logout } from '../../live/api';
import { MOCK } from './shared';
import Heading from './Heading.vue';
import Notice from './Notice.vue';
import AuthRequired from './AuthRequired.vue';
import RemoteState from './RemoteState.vue';
const router = useRouter(), works = useRemote(() => session.loggedIn ? '/works' : null), orders = useRemote(() => session.loggedIn ? '/orders' : null);
const draft = reactive({ display_name: '', email: '' }), busy = ref(false), error = ref(''), message = ref('');
watch(() => session.user, user => { if (user) { draft.display_name = user.display_name || ''; draft.email = user.email || ''; } }, { immediate: true });
const user = computed(() => session.user || {}), name = computed(() => user.value.display_name || user.value.username || '你');
async function save() { busy.value = true; error.value = ''; message.value = ''; try { await request('/users/me', { method: 'PUT', body: { display_name: draft.display_name.trim(), email: draft.email.trim() } }); await refreshSession(); message.value = '个人资料已保存'; } catch (e) { error.value = e; } finally { busy.value = false; } }
function signOut() { logout(); router.push('/'); }
</script>
<template><AuthRequired v-if="!session.loggedIn" :ready="session.ready" /><main v-else class="page user-page"><Heading eyebrow="A LITTLE ABOUT YOU" :title="'你好，' + name + '。'">让每一次创作，都更贴近自己。</Heading><div class="user-profile-grid"><aside class="panel user-identity"><span class="user-avatar">{{ name.slice(0, 1) }}</span><h2>{{ name }}</h2><span class="badge">{{ user.role === 'admin' ? '管理员' : '已登录' }}</span><p class="muted">{{ user.email || user.username }}</p><div class="user-stats"><RouterLink to="/works"><strong>{{ works.data?.length ?? '—' }}</strong><span>我的作品</span></RouterLink><RouterLink to="/orders"><strong>{{ orders.data?.length ?? '—' }}</strong><span>我的订单</span></RouterLink></div><RemoteState :remote="works" /><RemoteState :remote="orders" /><button class="button secondary" @click="signOut">退出登录</button></aside><div class="user-settings"><form class="panel user-section" @submit.prevent="save"><p class="eyebrow">PERSONAL INFO</p><h2>个人资料</h2><div class="form-grid"><label class="field">用户名<input :value="user.username || ''" readonly /></label><label class="field">昵称<input v-model="draft.display_name" maxlength="50" autocomplete="nickname" /></label><label class="field">邮箱<input v-model="draft.email" type="email" maxlength="120" autocomplete="email" /></label><label class="field">手机号<input disabled :placeholder="MOCK" /></label></div><Notice :error="error" :message="message" /><div class="row-actions"><button class="button primary" :disabled="busy">{{ busy ? '保存中…' : '保存资料' }}</button></div></form><section class="panel user-section"><p class="eyebrow">PRIVACY &amp; PREFERENCES</p><h2>隐私与偏好</h2><p class="notice">{{ MOCK }}</p><label v-for="label in ['保留原始照片偏好', '接收创作提醒', '允许作品展示']" :key="label" class="user-toggle"><span><strong>{{ label }}</strong><small class="muted">{{ MOCK }}</small></span><input type="checkbox" disabled :checked="false" /></label><RouterLink class="user-privacy" to="/help?topic=privacy">了解照片与隐私说明 ↗</RouterLink></section></div></div></main></template>
