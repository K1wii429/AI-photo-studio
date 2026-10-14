<script setup>
import Notice from './Notice.vue';
defineProps({ remote: Object });
</script>
<template><p v-if="remote.loading" class="muted" role="status">正在加载…</p><div v-if="remote.error" class="live-user-error"><Notice :error="remote.error" /><button class="button secondary" @click="remote.reload">重新加载</button></div></template>
