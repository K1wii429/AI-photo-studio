<script setup>defineProps({ eyebrow: String, title: String });</script>
<template><header class="page-heading user-heading"><h1>{{ title }}</h1><p class="muted"><slot /></p></header></template>
