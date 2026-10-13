<script setup>
import { ref, computed } from 'vue';
import { Search } from 'lucide-vue-next';
import { useRemote } from '../../live/api';
import { MOCK } from './managementData';
import LoadState from './LoadState.vue';
import MockButton from './MockButton.vue';

const remote = useRemote('/admin/users');
const search = ref('');
const users = computed(() => (Array.isArray(remote.data) ? remote.data : []).filter(user => String(user.username).includes(search.value)));
const roles = { admin: '管理员', staff: '工作人员', user: '用户' };
</script>

<template>
  <div class="toolbar management-toolbar">
    <label class="management-search"><Search :size="17" /><input v-model="search" placeholder="搜索真实用户名称" aria-label="搜索真实用户" /></label>
  </div>
  <LoadState :remote="remote" />
  <div v-if="!remote.loading && !remote.error" class="panel management-glass table-wrap management-table">
    <table><thead><tr><th>用户</th><th>角色</th><th>操作</th></tr></thead>
      <tbody><tr v-for="user in users" :key="user.id">
        <td><div class="management-person"><span>{{ String(user.username).slice(0, 1) }}</span><div><strong>{{ user.username }}</strong><small>ID {{ user.id }}</small></div></div></td>
        <td><span class="badge management-status">{{ roles[user.role] || user.role }}</span></td>
        <td><MockButton label="修改角色" /><br /><MockButton label="停用 / 恢复账户" /></td>
      </tr></tbody>
    </table>
    <div v-if="!users.length" class="empty-state">没有匹配的用户</div>
  </div>
  <p class="management-demo-note muted">用户列表来自服务端。账户权限和禁用功能尚无接口：{{ MOCK }}。</p>
</template>
