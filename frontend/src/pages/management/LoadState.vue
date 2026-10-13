<script setup>
defineProps({ remote: { type: Object, required: true } });
</script>

<template>
  <p v-if="remote.loading" role="status" class="muted">正在读取服务数据…</p>
  <div v-else-if="remote.error" class="management-live-error" role="alert">
    <p>{{ String(remote.error.message || remote.error) }}</p>
    <button class="button secondary" @click="remote.reload()">重新加载</button>
  </div>
</template>
