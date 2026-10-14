<script setup>
import { session } from '../../live/api';
import AccessNotice from './AccessNotice.vue';
import StaffWorkbench from './StaffWorkbench.vue';
</script>

<template>
  <main v-if="!session.ready" class="page"><p role="status">正在验证账户权限…</p></main>
  <AccessNotice v-else-if="!session.loggedIn || !['admin', 'staff'].includes(session.user?.role)" staff />
  <StaffWorkbench v-else />
</template>
