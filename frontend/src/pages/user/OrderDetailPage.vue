<script setup>
import { ref, computed } from 'vue';
import { useRoute } from 'vue-router';
import { session, request, useRemote, saveDownload } from '../../live/api';
import PrivateImage from '../../live/PrivateImage.vue';
import { MOCK, statusNames, money } from './shared';
import Heading from './Heading.vue';
import Notice from './Notice.vue';
import RemoteState from './RemoteState.vue';
import AuthRequired from './AuthRequired.vue';
import Dialog from './Dialog.vue';
const route = useRoute(), remote = useRemote(() => session.loggedIn ? '/orders' : null);
const order = computed(() => (remote.data || []).find(item => String(item.id) === String(route.params.id)));
const work = useRemote(() => session.loggedIn && order.value ? '/works/' + order.value.work_id : null);
const action = ref(''), busy = ref(false), error = ref(''), message = ref('');
const title = computed(() => work.data?.title || '作品 #' + order.value?.work_id);
const steps = Object.entries(statusNames), progress = computed(() => steps.findIndex(([code]) => code === order.value?.status));
async function execute() {
  busy.value = true; error.value = '';
  try {
    if (action.value === 'pay') { await request('/orders/' + order.value.id + '/pay', { method: 'POST' }); message.value = '模拟支付状态已保存，没有扣款'; }
    else if (action.value === 'deliver') { await request('/orders/' + order.value.id + '/deliver', { method: 'POST' }); message.value = '作品已交付，可下载高清文件'; }
    else await saveDownload(order.value.work_id);
    remote.reload(); action.value = '';
  } catch (e) { error.value = e; } finally { busy.value = false; }
}
async function download() { busy.value = true; error.value = ''; try { await saveDownload(order.value.work_id); message.value = '高清文件已下载'; } catch (e) { error.value = e; } finally { busy.value = false; } }
function open(value) { error.value = ''; action.value = value; }
</script>
<template>
  <AuthRequired v-if="!session.loggedIn" :ready="session.ready" />
  <main v-else-if="!order" class="page user-page"><RemoteState :remote="remote" /><h1 v-if="!remote.loading && !remote.error">没有找到这个订单</h1><RouterLink to="/orders" class="button primary">返回订单</RouterLink></main>
  <main v-else class="page user-page"><RouterLink class="muted" to="/orders">← 返回订单</RouterLink><Heading eyebrow="ORDER DETAILS" title="你的影像，正在抵达。">订单 #{{ order.id }}</Heading><Notice :error="error" :message="message" /><RemoteState :remote="remote" /><RemoteState :remote="work" /><div class="user-detail-grid"><section class="panel user-order-summary"><PrivateImage v-if="work.data" :src="work.data.image_path" :alt="title" /><div><span class="badge">{{ statusNames[order.status] || order.status }}</span><h2>{{ title }}</h2><p class="muted">作品 #{{ order.work_id }}</p><p class="user-amount">¥{{ money(order.amount) }}</p><p class="muted">高清数字文件 · 在线交付</p></div></section><section class="panel user-next"><p class="eyebrow">NEXT STEP</p><h2>{{ order.status === 'pending' ? '让好照片成为你的。' : order.status === 'delivered' ? '作品已准备好。' : '你的高清作品等待交付。' }}</h2><p class="notice">支付：{{ MOCK }}。此接口仅模拟支付，不会扣款。交付与高清下载使用真实作品文件。</p><div class="row-actions"><button v-if="order.status === 'pending'" :disabled="busy" class="button primary" @click="open('pay')">模拟支付 ¥{{ money(order.amount) }}</button><button v-if="order.status === 'paid'" :disabled="busy" class="button primary" @click="open('deliver')">确认电子交付</button><button v-if="order.status === 'delivered'" :disabled="busy" class="button primary" @click="download">下载高清作品</button><button v-for="label in ['取消订单', '申请退款', '申请重做']" :key="label" class="button secondary" :title="MOCK" @click="message = (label === '申请退款' ? '退款' : label === '申请重做' ? '重做' : label) + '：' + MOCK">{{ label }} · {{ MOCK }}</button><RouterLink class="button secondary" to="/help">订单帮助</RouterLink></div></section></div><section class="panel user-progress"><h2>订单进度</h2><div class="user-steps"><div v-for="([code, name], i) in steps" :key="code" :class="{ done: progress >= i }"><span>{{ i + 1 }}</span><strong>{{ name }}{{ code === 'paid' ? '（模拟）' : '' }}</strong></div></div></section><Dialog v-if="action" :title="action === 'pay' ? '确认模拟支付？' : '确认电子交付？'" @close="!busy && (action = '')"><p class="muted">{{ action === 'pay' ? '支付：' + MOCK + '。将更新服务器订单状态，不会产生实际支付。' : '将订单标记为已交付，完成后可下载原始高清作品。' }}</p><Notice :error="error" /><div class="row-actions"><button :disabled="busy" class="button secondary" @click="action = ''">返回</button><button :disabled="busy" class="button primary" @click="execute">{{ busy ? '处理中…' : action === 'pay' ? '确认模拟支付' : '确认交付' }}</button></div></Dialog></main>
</template>
