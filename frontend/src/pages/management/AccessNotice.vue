<script setup>
import { ShieldCheck } from 'lucide-vue-next';
defineProps({ staff: Boolean });
</script>

<template>
  <main class="page production-page">
    <section class="panel management-glass">
      <ShieldCheck :size="30" />
      <h1>暂无访问权限</h1>
      <p class="muted">{{ staff ? '此工作台需要工作人员或管理员账户。' : '此工作台需要真实管理员账户。' }}</p>
      <RouterLink class="button primary" to="/login">前往登录</RouterLink>
    </section>
  </main>
</template>
