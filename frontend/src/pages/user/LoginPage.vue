<script setup>
import { ArrowUpRight } from 'lucide-vue-next';
import { ref, reactive } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { login, session } from '../../live/api';
import { safeNextPath } from '../../lib/apiCore';
import Notice from './Notice.vue';
const router = useRouter(), route = useRoute(), mode = ref('login'), show = ref(false), error = ref(''), busy = ref(false);
const form = reactive({ username: '', password: '', confirm: '', agree: false });
function switchMode(value) {
  if (busy.value) return;
  mode.value = value; error.value = ''; form.password = ''; form.confirm = ''; show.value = false;
}
async function submit() {
  if (busy.value) return;
  error.value = '';
  const identifier = form.username.trim();
  if (!identifier) { error.value = mode.value === 'register' ? '请输入用户名' : '请输入用户名、邮箱或手机号'; return; }
  if (mode.value === 'register' && (identifier.length < 3 || identifier.length > 50 || /\s/u.test(identifier))) { error.value = '用户名需为 3–50 个字符，不能包含空格'; return; }
  if (!form.password || (mode.value === 'register' && form.password.length < 6)) { error.value = '密码至少需要 6 个字符'; return; }
  if (mode.value === 'register' && form.password !== form.confirm) { error.value = '两次密码输入不一致'; return; }
  if (mode.value === 'register' && !form.agree) { error.value = '请阅读并同意照片与隐私说明'; return; }
  busy.value = true;
  try {
    const user = await login(identifier, form.password, mode.value === 'register');
    if (user) await router.replace(safeNextPath(route.query.next));
  } catch (e) { error.value = e; }
  finally { busy.value = false; }
}
</script>
<template>
  <main class="page user-login-page">
    <img class="login-scene" src="/images/rim.webp" alt="">
    <section class="panel user-login-panel">
      <div class="user-login-tabs"><button v-for="value in ['login', 'register']" :key="value" :disabled="busy" :class="{ selected: mode === value }" :aria-pressed="mode === value" @click="switchMode(value)">{{ value === 'login' ? '登录' : '注册' }}</button></div>
      <h1 :key="mode">{{ mode === 'login' ? '欢迎回来' : '创建账号' }}</h1>
      <p v-if="session.loggedIn" class="notice">当前已登录 {{ session.user?.display_name || session.user?.username }}。<RouterLink to="/profile">前往个人中心 ↗</RouterLink></p>
      <form :key="mode" :aria-busy="busy" @submit.prevent="submit">
        <label class="field">{{ mode === 'register' ? '用户名' : '用户名 / 邮箱 / 手机号' }}<input v-model="form.username" :disabled="busy" :minlength="mode === 'register' ? 3 : 1" :maxlength="mode === 'register' ? 50 : 120" required autocomplete="username" autocapitalize="none" :placeholder="mode === 'register' ? '3–50 个字符，不含空格' : '输入账号或已绑定的联系方式'" /></label>
        <label class="field">密码<div class="user-password"><input v-model="form.password" :disabled="busy" :type="show ? 'text' : 'password'" :minlength="mode === 'register' ? 6 : 1" maxlength="64" required :autocomplete="mode === 'register' ? 'new-password' : 'current-password'" :placeholder="mode === 'register' ? '6–64 个字符' : '输入密码'" /><button type="button" :aria-label="show ? '隐藏密码' : '显示密码'" :aria-pressed="show" @click="show = !show">{{ show ? '隐藏' : '显示' }}</button></div></label>
        <template v-if="mode === 'register'"><label class="field">确认密码<input v-model="form.confirm" :disabled="busy" :type="show ? 'text' : 'password'" minlength="6" maxlength="64" required autocomplete="new-password" placeholder="再次输入密码" /></label><label class="user-agreement"><input v-model="form.agree" :disabled="busy" type="checkbox" required /><span>我已阅读并同意<RouterLink to="/help?topic=privacy">照片与隐私说明</RouterLink></span></label></template>
        <Notice :error="error || session.error" /><button :disabled="busy" class="button primary user-full" type="submit">{{ busy ? '处理中…' : mode === 'login' ? '登录' : '创建账号' }}<ArrowUpRight :size="18"/></button>
      </form>
      <RouterLink view-transition class="button secondary user-full user-guest" to="/styles">先浏览风格</RouterLink><p class="muted user-footnote">可在个人中心绑定邮箱或手机号，用于下次登录。</p>
    </section>
  </main>
</template>
<style scoped>
.user-login-page {
  display:flex; position:relative; min-height:100svh; max-width:none; isolation:isolate;
  padding:118px max(var(--space),10vw) 46px; align-items:center;
}
.login-scene,.user-login-page::before { position:absolute; inset:0; width:100%; height:100%; z-index:-2; object-position:55% 36% }
.user-login-page::before { content:""; z-index:-1; background:linear-gradient(90deg,#061224ba,transparent 70%),linear-gradient(#09132366,transparent 35%,#08101c36) }
.user-login-panel { width:min(440px,100%); border-color:#d7ebff3b; background:linear-gradient(135deg,#ecf6ff13,transparent 45%),#131f308a; backdrop-filter:blur(36px); padding:34px }
.user-login-panel h1 { font-size:32px; font-weight:600; margin:0; animation:rise .32s var(--ease) }
.user-login-tabs { position:relative; background:#0c14224d; border:1px solid var(--line); border-radius:32px; margin-bottom:26px; padding:4px; gap:0 }
.user-login-tabs::before { content:""; position:absolute; inset:4px auto 4px 4px; width:calc(50% - 4px); background:#ffffff24; box-shadow:inset 0 1px 1px #ffffff3d; border-radius:25px; transition:transform .36s var(--spring) }
.user-login-tabs:has(:last-child.selected)::before { transform:translateX(100%) }
.user-login-tabs button { position:relative; flex:1; font-size:14px; height:40px; border:none; padding:0; color:var(--muted); border-radius:25px }
.user-login-tabs .selected { color:white; font-weight:600 }
.user-password button,.user-agreement a { color:var(--accent) }
.user-login-panel .user-footnote { margin:18px 0 0; font-size:13px!important }
.user-login-panel .field { margin-block:20px; gap:9px }
form { animation:rise .3s var(--ease) }
@media(max-width:850px) {
 .user-login-page { padding:108px var(--space) 46px; justify-content:center }
 .login-scene { object-position:70% center }
 .user-login-panel { padding:24px; background-color:#101b2bbd }
 .user-login-panel .field input { font-size:16px }
}

@media(max-width:620px) and (max-height:750px) {
 .user-login-page { padding-block:80px 24px }
 .user-login-panel { padding:18px }
 .user-login-panel h1 { font-size:26px }
 .user-login-panel .field { margin-block:14px; gap:6px }
 .user-login-tabs { margin-bottom:16px }
}
</style>
