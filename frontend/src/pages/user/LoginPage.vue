<script setup>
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
    <section class="user-login-intro"><p class="eyebrow">A NEW WAY TO SEE YOURSELF</p><h1>每一面，<br />都可以很出色。</h1><p class="muted">留住自然的你，探索更多可能。</p><div class="user-login-image"><img src="/images/portrait.png" alt="自然光人像示例" /><span>YOUR NEXT CHAPTER.</span></div></section>
    <section class="panel user-login-panel">
      <div class="user-login-tabs"><button v-for="value in ['login', 'register']" :key="value" :disabled="busy" :class="{ selected: mode === value }" :aria-pressed="mode === value" @click="switchMode(value)">{{ value === 'login' ? '登录' : '注册' }}</button></div>
      <h2>{{ mode === 'login' ? '欢迎回来。' : '从这里认识新的你。' }}</h2><p class="muted">登录后，保存作品并管理你的创作。</p>
      <p v-if="session.loggedIn" class="notice">当前已登录 {{ session.user?.display_name || session.user?.username }}。<RouterLink to="/profile">前往个人中心 ↗</RouterLink></p>
      <form :aria-busy="busy" @submit.prevent="submit">
        <label class="field">{{ mode === 'register' ? '用户名' : '用户名 / 邮箱 / 手机号' }}<input v-model="form.username" :disabled="busy" :minlength="mode === 'register' ? 3 : 1" :maxlength="mode === 'register' ? 50 : 120" required autocomplete="username" autocapitalize="none" :placeholder="mode === 'register' ? '3–50 个字符，不含空格' : '输入账号或已绑定的联系方式'" /></label>
        <label class="field">密码<div class="user-password"><input v-model="form.password" :disabled="busy" :type="show ? 'text' : 'password'" :minlength="mode === 'register' ? 6 : 1" maxlength="64" required :autocomplete="mode === 'register' ? 'new-password' : 'current-password'" :placeholder="mode === 'register' ? '6–64 个字符' : '输入密码'" /><button type="button" :aria-label="show ? '隐藏密码' : '显示密码'" :aria-pressed="show" @click="show = !show">{{ show ? '隐藏' : '显示' }}</button></div></label>
        <template v-if="mode === 'register'"><label class="field">确认密码<input v-model="form.confirm" :disabled="busy" :type="show ? 'text' : 'password'" minlength="6" maxlength="64" required autocomplete="new-password" placeholder="再次输入密码" /></label><label class="user-agreement"><input v-model="form.agree" :disabled="busy" type="checkbox" required /><span>我已阅读并同意<RouterLink to="/help?topic=privacy">照片与隐私说明</RouterLink></span></label></template>
        <Notice :error="error || session.error" /><button :disabled="busy" class="button primary user-full" type="submit">{{ busy ? '处理中…' : mode === 'login' ? '登录 ↗' : '创建账号 ↗' }}</button>
      </form>
      <RouterLink class="button secondary user-full user-guest" to="/styles">先浏览风格</RouterLink><p class="muted user-footnote">注册后可在个人中心绑定邮箱或手机号，并用于密码登录。作品与个人资料保存在你的账号下。</p>
    </section>
  </main>
</template>
