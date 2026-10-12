<script setup>defineProps({error:[String,Error,Object]})</script>
<template><p v-if="error" class="notice live-error" role="alert">{{error.message||error}}</p></template>
