<script setup>
import { MOCK } from './managementData';
defineProps({ label: { type: String, required: true } });
</script>

<template>
  <button class="management-text-button management-live-disabled" disabled>{{ label }} · {{ MOCK }}</button>
</template>
