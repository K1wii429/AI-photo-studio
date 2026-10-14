<script setup>
import { computed, ref } from 'vue';
import { Wallet, PackageCheck, RotateCcw, ShieldCheck } from 'lucide-vue-next';
import { request, useRemote } from '../../live/api';
import PrivateImage from '../../live/PrivateImage.vue';
import LoadState from './LoadState.vue';

// F28 订单制作 / F29 支付对账 / F33 售后工单 / F34 内容审核 都由成员D 的后台接口支撑
const tabs = [
  ['orders', '订单制作', PackageCheck],
  ['payments', '支付对账', Wallet],
  ['after-sales', '售后工单', RotateCcw],
  ['review', '内容审核', ShieldCheck],
];
const orderFilters = [['', '全部'], ['paid', '已支付'], ['producing', '制作中'], ['delivered', '已交付'], ['after_sale', '售后中'], ['refunded', '已退款']];
const tab = ref('orders'), orderStatus = ref('');
const busy = ref(false), message = ref(''), failure = ref(''), notes = ref({});

const orders = useRemote('/admin/orders');
const payments = useRemote(() => tab.value === 'payments' ? '/admin/payments?needs_confirm=true' : null);
const tickets = useRemote(() => tab.value === 'after-sales' ? '/admin/after-sales' : null);
const works = useRemote(() => tab.value === 'review' ? '/admin/works?review_status=pending' : null);

const rows = computed(() => { const value = orders.data; return Array.isArray(value) ? value : []; });
const visibleOrders = computed(() => rows.value.filter(order => !orderStatus.value || order.status === orderStatus.value));
const queue = computed(() => ({ orders: rows.value.filter(order => ['paid', 'producing'].includes(order.status)).length, payments: payments.data?.total || 0, afterSales: tickets.data?.total || 0, review: works.data?.total || 0 }));

async function run(task, ok) {
  if (busy.value) return;
  busy.value = true; failure.value = ''; message.value = '';
  try { await task(); message.value = ok; await Promise.all([orders.reload(), payments.reload(), tickets.reload(), works.reload()]); }
  catch (error) { failure.value = error.message || '操作失败'; }
  finally { busy.value = false; }
}
const move = (order, status) => run(() => request(`/admin/orders/${order.id}/status`, { method: 'POST', body: { status } }), `订单 ${order.order_no} 已更新`);
const confirm = (payment, status) => run(() => request(`/admin/payments/${payment.id}/confirm`, { method: 'POST', body: { status, note: notes.value['p' + payment.id] || '' } }), status === 'success' ? '已确认收款' : '已标记支付失败');
const settle = (ticket, status) => run(() => request(`/admin/after-sales/${ticket.id}`, { method: 'PATCH', body: { status, resolution: notes.value['t' + ticket.id] || '' } }), '售后工单已更新');
const review = (work, status) => run(() => request(`/admin/works/${work.id}/review`, { method: 'PATCH', body: { status, note: notes.value['w' + work.id] || '' } }), status === 'approved' ? '内容已通过' : '内容已驳回');
</script>

<template>
  <main class="page production-page">
    <div class="page-heading">
      <div><p class="eyebrow">STUDIO / PRODUCTION DESK</p><h1>每一张，都认真对待。</h1><p class="muted">从制作到交付，让好作品顺利抵达。</p></div>
      <span class="badge management-status">真实服务</span>
    </div>
    <div class="production-stats">
      <div class="management-glass"><PackageCheck :size="20" /><span>待制作 / 制作中</span><strong>{{ queue.orders }}</strong></div>
      <div class="management-glass"><Wallet :size="20" /><span>待确认支付</span><strong>{{ queue.payments }}</strong></div>
      <div class="management-glass"><RotateCcw :size="20" /><span>售后工单</span><strong>{{ queue.afterSales }}</strong></div>
      <div class="management-glass"><ShieldCheck :size="20" /><span>待审核内容</span><strong>{{ queue.review }}</strong></div>
    </div>
    <div class="toolbar management-toolbar">
      <div class="segmented"><button v-for="[id, label] in tabs" :key="id" :class="{ active: tab === id }" :aria-pressed="tab === id" @click="tab = id">{{ label }}</button></div>
      <select v-if="tab === 'orders'" v-model="orderStatus" aria-label="订单状态筛选"><option v-for="[code, label] in orderFilters" :key="code" :value="code">{{ label }}</option></select>
    </div>
    <p v-if="message" class="management-live-success" role="status">{{ message }}</p>
    <p v-if="failure" class="management-live-error" role="alert">{{ failure }}</p>

    <template v-if="tab === 'orders'">
      <LoadState :remote="orders" />
      <div v-if="!orders.loading && !orders.error" class="panel management-glass table-wrap management-table">
        <table><thead><tr><th>订单</th><th>规格</th><th>金额</th><th>状态</th><th>操作</th></tr></thead>
          <tbody><tr v-for="order in visibleOrders" :key="order.id">
            <td><div class="management-order"><div><strong>{{ order.item_name }}</strong><small>{{ order.order_no }} · 作品 #{{ order.work_id }}</small></div></div></td>
            <td class="muted">{{ order.spec?.spec || '—' }} / {{ order.spec?.background || '—' }} · {{ order.quantity }} 份</td>
            <td>¥{{ order.amount.toFixed(2) }}</td>
            <td><span class="badge management-status">{{ order.status_label }}</span></td>
            <td><button v-if="order.status === 'paid'" class="management-text-button" :disabled="busy" @click="move(order, 'producing')">开始制作</button><button v-if="['paid', 'producing'].includes(order.status)" class="management-text-button" :disabled="busy" @click="move(order, 'delivered')">交付成片</button><span v-if="order.status === 'delivered'" class="muted">已交付 · 下载 {{ order.download_count }} 次</span><span v-if="['pending', 'cancelled', 'refunded', 'after_sale'].includes(order.status)" class="muted">无需操作</span></td>
          </tr></tbody>
        </table>
        <div v-if="!visibleOrders.length" class="empty-state">当前筛选下没有订单</div>
      </div>
    </template>

    <template v-else-if="tab === 'payments'">
      <LoadState :remote="payments" />
      <div v-if="!payments.loading && !payments.error" class="panel management-glass table-wrap management-table">
        <table><thead><tr><th>支付流水</th><th>订单</th><th>金额</th><th>状态</th><th>对账</th></tr></thead>
          <tbody><tr v-for="payment in payments.data?.items || []" :key="payment.id">
            <td><div class="management-order"><div><strong>{{ payment.payment_no }}</strong><small>{{ payment.channel }} · {{ payment.fail_reason || '—' }}</small></div></div></td>
            <td class="muted">{{ payment.order_no || '#' + payment.order_id }}</td>
            <td>¥{{ payment.amount.toFixed(2) }}</td>
            <td><span class="badge management-status">{{ payment.status_label }}</span></td>
            <td><input v-model="notes['p' + payment.id]" placeholder="对账备注" aria-label="对账备注" /><button class="management-text-button" :disabled="busy" @click="confirm(payment, 'success')">确认收款</button><button class="management-text-button" :disabled="busy" @click="confirm(payment, 'failed')">标记失败</button></td>
          </tr></tbody>
        </table>
        <div v-if="!payments.data?.items?.length" class="empty-state">没有待确认的支付流水</div>
      </div>
    </template>

    <template v-else-if="tab === 'after-sales'">
      <LoadState :remote="tickets" />
      <div v-if="!tickets.loading && !tickets.error" class="panel management-glass table-wrap management-table">
        <table><thead><tr><th>工单</th><th>订单</th><th>用户</th><th>状态</th><th>处理</th></tr></thead>
          <tbody><tr v-for="ticket in tickets.data?.items || []" :key="ticket.id">
            <td><div class="management-order"><div><strong>{{ ticket.type_label }} · #{{ ticket.id }}</strong><small>{{ ticket.reason }}</small></div></div></td>
            <td class="muted">{{ ticket.order_no || '#' + ticket.order_id }}</td>
            <td class="muted">{{ ticket.username }}</td>
            <td><span class="badge management-status">{{ ticket.status_label }}</span></td>
            <td><input v-model="notes['t' + ticket.id]" placeholder="处理说明（驳回必填）" aria-label="售后处理说明" /><button v-if="['pending', 'processing'].includes(ticket.status)" class="management-text-button" :disabled="busy || !notes['t' + ticket.id]" @click="settle(ticket, 'approved')">通过</button><button v-if="['pending', 'processing'].includes(ticket.status)" class="management-text-button" :disabled="busy || !notes['t' + ticket.id]" @click="settle(ticket, 'rejected')">驳回</button><button v-if="ticket.status === 'approved'" class="management-text-button" :disabled="busy" @click="settle(ticket, 'done')">标记完成</button><span v-if="['rejected', 'done'].includes(ticket.status)" class="muted">{{ ticket.resolution || '已结束' }}</span></td>
          </tr></tbody>
        </table>
        <div v-if="!tickets.data?.items?.length" class="empty-state">没有售后工单</div>
      </div>
    </template>

    <template v-else>
      <LoadState :remote="works" />
      <div v-if="!works.loading && !works.error" class="management-review-grid">
        <article v-for="work in works.data?.items || []" :key="work.id" class="panel management-glass management-review-card">
          <PrivateImage :src="work.image_path" :alt="work.title" />
          <div><span class="badge management-status">{{ work.review_status_label }}</span><h2>{{ work.title }}</h2><p class="muted">{{ work.username }} · 作品 #{{ work.id }}</p><input v-model="notes['w' + work.id]" placeholder="审核备注（驳回必填）" aria-label="审核备注" /><button class="management-text-button" :disabled="busy" @click="review(work, 'approved')">通过审核</button><button class="management-text-button" :disabled="busy || !notes['w' + work.id]" @click="review(work, 'rejected')">驳回</button></div>
        </article>
        <div v-if="!works.data?.items?.length" class="empty-state">没有待审核的内容</div>
      </div>
    </template>
  </main>
</template>
