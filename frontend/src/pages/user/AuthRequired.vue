<script setup>
import { useRoute } from 'vue-router';
import Heading from './Heading.vue';
defineProps({ ready: Boolean });
const route = useRoute();
</script>
<template><main class="page user-page"><Heading eyebrow="YOUR PERSONAL SPACE" :title="ready ? '登录后，继续你的创作。' : '正在恢复登录状态…'">{{ ready ? '登录后可查看你的作品、订单与个人资料。' : '' }}</Heading><RouterLink v-if="ready" class="button primary" :to="'/login?next=' + encodeURIComponent(route.path)">前往登录 ↗</RouterLink></main></template>
