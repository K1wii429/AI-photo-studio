<script setup>
import { errorText } from './shared';
defineProps({ error: [String, Object], message: String });
</script>
<template><p v-if="error" class="user-error" role="alert">{{ errorText(error) }}</p><p v-if="message" class="notice" role="status">{{ message }}</p></template>
