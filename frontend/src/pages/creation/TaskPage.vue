<script setup>
import { ref, computed, watch, onBeforeUnmount } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { Sparkles, Check, ArrowRight } from 'lucide-vue-next';
import { request, session, useRemote } from '../../live/api';
import PrivateImage from '../../live/PrivateImage.vue';
import ErrorNotice from '../../live/ErrorNotice.vue';
import MockNotice from '../../live/MockNotice.vue';
const route = useRoute(), router = useRouter(), remote = useRemote(() => session.loggedIn && route.params.id ? '/tasks/' + route.params.id : null);
const task = computed(() => remote.data), chosen = ref(0), busy = ref(false), error = ref('');
const canQueryCloud = computed(() => task.value?.params?._cloud_job && !['FAILED', 'CANCELED'].includes(task.value.params._cloud_job.state));
let timer, controller = new AbortController(), alive = true, operation = 0;
function clearOperation() { operation++; controller.abort(); controller = new AbortController(); busy.value = false; chosen.value = 0; error.value = ''; }
watch(() => session.revision, clearOperation, {flush:'sync'});
watch([() => remote.data, () => remote.error], () => { clearTimeout(timer); if (['pending','running'].includes(task.value?.status) && !remote.error) timer = setTimeout(() => remote.reload(), 1500); }, { immediate:true });
watch(() => route.params.id, () => { clearTimeout(timer); clearOperation(); });
onBeforeUnmount(() => { alive = false; clearTimeout(timer); controller.abort(); });
async function save(edit) {
  if (busy.value || !task.value?.results?.[chosen.value]) return;
  busy.value = true; error.value = ''; const expected = operation;
  try { const work = await request('/works', { method:'POST', body:{ task_id:task.value.id, result_index:chosen.value, title:'AI照相馆 · 方案 ' + (chosen.value + 1) }, signal:controller.signal }); if (alive && expected === operation) router.push(edit ? '/editor/' + work.id : '/works'); }
  catch (e) { if (alive && expected === operation && e.name !== 'AbortError') error.value = e.message; } finally { if (alive && expected === operation) busy.value = false; }
}
async function retry() { if (busy.value) return; busy.value = true; error.value = ''; const expected = operation; try { const next = await request('/tasks/' + route.params.id + '/retry', { method:'POST', signal:controller.signal }); if (alive && expected === operation) router.push('/tasks/' + next.id); } catch (e) { if (alive && expected === operation && e.name !== 'AbortError') error.value = e.message; } finally { if (alive && expected === operation) busy.value = false; } }
</script>
<template>
  <main class="page"><header class="page-heading"><div><p class="eyebrow">PORTRAIT IN PROGRESS</p><h1>{{ task?.status === 'done' ? '选一张，更像你的。' : task?.status === 'failed' ? '作品需要再试一次' : '作品正在准备' }}</h1></div><RouterLink to="/studio" class="button secondary">返回创作</RouterLink></header><ErrorNotice :error="remote.error || error" /><button v-if="remote.error" class="button secondary" @click="remote.reload">重新读取任务</button>
    <RouterLink v-if="!session.loggedIn" to="/login">请先登录</RouterLink>
    <template v-else-if="task"><MockNotice v-if="task.mock">本任务返回的是模拟生成结果</MockNotice>
      <template v-if="task.status === 'done'"><div class="result-grid"><button v-for="(src,index) in task.results" :key="index" class="result-card" :class="{ selected:chosen === index }" @click="chosen = index"><PrivateImage :src="src" :alt="'方案 ' + (index + 1)" /><div><span>方案 0{{ index + 1 }}</span><Check v-if="chosen === index" :size="16" /></div></button></div><div class="result-actions"><button class="button secondary" :disabled="busy || !task.results?.length" @click="save(false)">保存到作品</button><button class="button primary" :disabled="busy || !task.results?.length" @click="save(true)">继续编辑<ArrowRight :size="17" /></button></div></template>
      <div v-else class="processing panel"><Sparkles :size="40" /><h2>{{ task.status === 'failed' ? (canQueryCloud ? '云端结果待确认' : '处理失败') : '正在整理你的照片' }}</h2><div class="progress-track"><span :style="{ width:task.progress + '%' }" /></div><p role="status" aria-live="polite">{{ task.progress }}% · {{ task.status === 'failed' ? '处理失败' : task.status === 'pending' ? '正在排队' : '处理中' }}</p><p class="muted">路线：{{ task.route === 'cloud' ? '千问云端' : '本地处理' }} · 照片 #{{ task.photo_id }}</p><template v-if="task.status !== 'failed'"><MockNotice>任务取消接口尚未实现</MockNotice><button class="button secondary" disabled>取消任务 · Mock</button></template><ErrorNotice :error="task.error" /><button v-if="task.status === 'failed'" class="button primary" :disabled="busy" @click="retry">{{ canQueryCloud ? '重新查询云端结果' : '重试任务' }}</button></div>
    </template><p v-else class="notice">正在读取任务…</p>
  </main>
</template>
