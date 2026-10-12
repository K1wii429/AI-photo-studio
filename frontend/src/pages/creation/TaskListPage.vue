<script setup>
import { Sparkles } from 'lucide-vue-next';
import { session, useRemote } from '../../live/api';
import ErrorNotice from '../../live/ErrorNotice.vue';
const remote = useRemote(() => session.loggedIn ? '/tasks' : null);
const labels = { done:'已完成', failed:'失败', pending:'排队中', running:'处理中' };
</script>
<template>
  <main class="page"><header class="page-heading"><div><h1>我的创作任务</h1><p class="muted">查看处理状态与生成方案。</p></div><RouterLink class="button primary" to="/studio">新建创作</RouterLink></header><ErrorNotice :error="remote.error" />
    <RouterLink v-if="!session.loggedIn" to="/login">请先登录</RouterLink>
    <div v-else class="task-list"><RouterLink v-for="t in remote.data || []" :key="t.id" class="panel task" :to="'/tasks/' + t.id"><Sparkles /><div><h3>创作 #{{ t.id }}</h3><p class="muted">{{ t.params?.category }} · {{ t.mock ? '功能未完成，暂时 Mock' : '真实处理' }}</p></div><span class="badge">{{ labels[t.status] || t.status }} · {{ t.progress }}%</span></RouterLink><div v-if="remote.data?.length === 0" class="empty-state">还没有创作任务。</div><p v-if="remote.loading" class="notice">正在读取任务…</p><button v-if="remote.error" class="button secondary" @click="remote.reload">重新读取任务</button></div>
  </main>
</template>
