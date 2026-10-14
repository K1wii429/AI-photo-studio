<script setup>
import { computed, ref } from 'vue';
import { Search } from 'lucide-vue-next';
import { request, useRemote } from '../../live/api';
import LoadState from './LoadState.vue';

// F31 用户与权限：角色调整、启停账号都由 /admin/users 真实接口支撑
const remote = useRemote('/admin/users?page_size=100');
const search = ref(''), roleFilter = ref(''), busy = ref(false), message = ref(''), failure = ref('');
const roles = { admin: '管理员', staff: '工作人员', user: '普通用户' };
const items = computed(() => remote.data?.items || []);
const users = computed(() => items.value.filter(user => (!roleFilter.value || user.role === roleFilter.value) && (String(user.username) + (user.display_name || '')).includes(search.value)));

async function run(task, ok) {
  if (busy.value) return;
  busy.value = true; failure.value = ''; message.value = '';
  try { await task(); message.value = ok; await remote.reload(); }
  catch (error) { failure.value = error.message || '操作失败'; }
  finally { busy.value = false; }
}
const setRole = (user, event) => run(() => request(`/admin/users/${user.id}`, { method: 'PATCH', body: { role: event.target.value } }), `${user.username} 的角色已更新`);
const toggleActive = user => run(() => request(`/admin/users/${user.id}`, { method: 'PATCH', body: { active: !user.active } }), user.active ? `${user.username} 已停用` : `${user.username} 已恢复`);
</script>

<template>
  <div class="toolbar management-toolbar">
    <label class="management-search"><Search :size="17" /><input v-model="search" placeholder="搜索用户名或昵称" aria-label="搜索用户" /></label>
    <select v-model="roleFilter" aria-label="按角色筛选"><option value="">全部角色</option><option v-for="(label, code) in roles" :key="code" :value="code">{{ label }}</option></select>
  </div>
  <p v-if="message" class="management-live-success" role="status">{{ message }}</p>
  <p v-if="failure" class="management-live-error" role="alert">{{ failure }}</p>
  <LoadState :remote="remote" />
  <div v-if="!remote.loading && !remote.error" class="panel management-glass table-wrap management-table">
    <table><thead><tr><th>用户</th><th>角色</th><th>订单 / 作品</th><th>状态</th><th>操作</th></tr></thead>
      <tbody><tr v-for="user in users" :key="user.id">
        <td><div class="management-person"><span>{{ String(user.username).slice(0, 1) }}</span><div><strong>{{ user.username }}</strong><small>{{ user.display_name || user.email || 'ID ' + user.id }}</small></div></div></td>
        <td><select :value="user.role" :disabled="busy" :aria-label="'修改 ' + user.username + ' 的角色'" @change="setRole(user, $event)"><option v-for="(label, code) in roles" :key="code" :value="code">{{ label }}</option></select></td>
        <td class="muted">{{ user.order_count }} / {{ user.work_count }}</td>
        <td><span class="badge management-status">{{ user.active ? '正常' : '已停用' }}</span></td>
        <td><button class="management-text-button" :disabled="busy" @click="toggleActive(user)">{{ user.active ? '停用账户' : '恢复账户' }}</button></td>
      </tr></tbody>
    </table>
    <div v-if="!users.length" class="empty-state">没有匹配的用户</div>
    <p class="management-demo-note muted">共 {{ remote.data?.total ?? 0 }} 个账号。停用后该账号无法登录，已签发的登录令牌也会立即失效。</p>
  </div>
</template>
