<script setup>
import { ref, onMounted, onBeforeUnmount } from 'vue';
import { X } from 'lucide-vue-next';
defineProps({ title: String });
const emit = defineEmits(['close']);
const panel = ref(null);
let prior;
function key(event) {
  if (event.key === 'Escape') emit('close');
  if (event.key !== 'Tab') return;
  const nodes = Array.from(panel.value?.querySelectorAll('button,input,a,textarea,select') || []).filter(node => !node.disabled);
  if (!nodes.length) return;
  const first = nodes[0], last = nodes[nodes.length - 1];
  if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
  else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
}
onMounted(() => { prior = document.activeElement; panel.value?.querySelector('input,button,a')?.focus(); document.addEventListener('keydown', key); });
onBeforeUnmount(() => { document.removeEventListener('keydown', key); prior?.focus(); });
</script>
<template><div class="modal-backdrop" @click.self="emit('close')"><section ref="panel" class="modal user-modal" role="dialog" aria-modal="true" :aria-label="title"><header><h2>{{ title }}</h2><button class="button secondary" aria-label="关闭对话框" @click="emit('close')">关闭 <X :size="16" /></button></header><slot /></section></div></template>
