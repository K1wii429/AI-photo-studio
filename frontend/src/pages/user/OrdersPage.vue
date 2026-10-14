<script setup>
import { ref, computed } from 'vue';
import { session, useRemote } from '../../live/api';
import PrivateImage from '../../live/PrivateImage.vue';
import { MOCK, statusNames, money } from './shared';
import Heading from './Heading.vue';
import RemoteState from './RemoteState.vue';
import AuthRequired from './AuthRequired.vue';

// F28 订单列表（成员D）：订单号、商品、规格、金额、状态全部来自服务端
const remote = useRemote(() => session.loggedIn ? '/orders' : null), works = useRemote(() => session.loggedIn ? '/works' : null);
const status = ref(''), search = ref('');
const statuses = [['', '全部'], ...Object.entries(statusNames)];
const workMap = computed(() => new Map((works.data || []).map(work => [work.id, work])));
const label = order => order.status_label || statusNames[order.status] || order.status;
const orders = computed(() => (remote.data || []).filter(order => (!status.value || order.status === status.value) && ((workMap.value.get(order.work_id)?.title || '') + order.order_no + order.item_name + order.id).includes(search.value.trim())));
</script>
<template><AuthRequired v-if="!session.loggedIn" :ready="session.ready" /><main v-else class="page user-page"><Heading eyebrow="YOUR ORDERS" title="从期待，到拥有。">查看作品订单与交付进度。</Heading><p class="notice">支付：{{ MOCK }}。尚未接入支付平台，模拟支付不会扣款。订单、支付流水与交付记录都保存在服务器。</p><div class="toolbar"><div class="segmented"><button v-for="[code, name] in statuses" :key="code" :class="{ active: status === code }" :aria-pressed="status === code" @click="status = code">{{ name }}</button></div><label class="user-search">搜索订单<input v-model="search" placeholder="订单号、商品或作品名称" /></label></div><RemoteState :remote="remote" /><RemoteState :remote="works" /><div class="user-orders"><RouterLink v-for="order in orders" :key="order.id" :to="'/orders/' + order.id" class="panel user-order"><PrivateImage v-if="workMap.get(order.work_id)" :src="workMap.get(order.work_id).image_path" :alt="workMap.get(order.work_id).title" /><div class="user-order-text"><p class="muted user-number">{{ order.order_no }} · 作品 #{{ order.work_id }}</p><h2>{{ workMap.get(order.work_id)?.title || order.item_name }}</h2><span class="badge">{{ label(order) }}</span></div><div class="user-price"><strong>¥{{ money(order.amount) }}</strong><span class="muted">{{ order.quantity }} 份 · 已下载 {{ order.download_count }} 次 · 查看详情 ↗</span></div></RouterLink></div><div v-if="!remote.loading && !remote.error && !orders.length" class="empty-state"><h2>这里暂时没有订单</h2><p>调整筛选，或为喜欢的作品创建订单。</p><RouterLink class="button primary" to="/works">查看我的作品</RouterLink></div></main></template>
