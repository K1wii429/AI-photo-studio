<script setup>
import { computed, ref } from 'vue';
import { request, useRemote } from '../../live/api';
import LoadState from './LoadState.vue';

// F28 订单管理 + F29 支付对账（成员D）
const statusFilters = [['', '全部'], ['pending', '待支付'], ['paid', '已支付'], ['producing', '制作中'], ['delivered', '已交付'], ['after_sale', '售后中'], ['refunded', '已退款'], ['cancelled', '已取消']];
const status = ref(''), search = ref(''), busy = ref(false), message = ref(''), failure = ref(''), notes = ref({});
const orders = useRemote('/admin/orders?limit=200');
const payments = useRemote('/admin/payments?page_size=50');

const rows = computed(() => (Array.isArray(orders.data) ? orders.data : []).filter(order => (!status.value || order.status === status.value) && ((order.order_no || '') + order.item_name).includes(search.value.trim())));

async function run(task, ok) {
  if (busy.value) return;
  busy.value = true; failure.value = ''; message.value = '';
  try { await task(); message.value = ok; await Promise.all([orders.reload(), payments.reload()]); }
  catch (error) { failure.value = error.message || '操作失败'; }
  finally { busy.value = false; }
}
const move = (order, target) => run(() => request(`/admin/orders/${order.id}/status`, { method: 'POST', body: { status: target, note: notes.value[order.id] || '' } }), `订单 ${order.order_no} 已更新`);
const confirmPayment = (payment, target) => run(() => request(`/admin/payments/${payment.id}/confirm`, { method: 'POST', body: { status: target, note: notes.value['p' + payment.id] || '' } }), target === 'success' ? '已确认收款' : '已标记支付失败');
</script>

<template>
  <div class="toolbar management-toolbar">
    <label class="management-search"><input v-model="search" placeholder="搜索订单号或商品名称" aria-label="搜索订单" /></label>
    <select v-model="status" aria-label="订单状态筛选"><option v-for="[code, label] in statusFilters" :key="code" :value="code">{{ label }}</option></select>
  </div>
  <p v-if="message" class="management-live-success" role="status">{{ message }}</p>
  <p v-if="failure" class="management-live-error" role="alert">{{ failure }}</p>
  <LoadState :remote="orders" />
  <div v-if="!orders.loading && !orders.error" class="panel management-glass table-wrap management-table">
    <table><thead><tr><th>订单 / 作品</th><th>规格</th><th>金额</th><th>状态</th><th>推进状态</th></tr></thead>
      <tbody><tr v-for="order in rows" :key="order.id">
        <td><div class="management-order"><div><strong>{{ order.item_name }}</strong><small>{{ order.order_no }} · 作品 #{{ order.work_id }}</small></div></div></td>
        <td class="muted">{{ order.spec?.spec || '—' }} / {{ order.spec?.background || '—' }} · {{ order.quantity }} 份</td>
        <td>¥{{ Number(order.amount).toFixed(2) }}</td>
        <td><span class="badge management-status">{{ order.status_label }}</span></td>
        <td>
          <input v-model="notes[order.id]" class="management-inline-input" placeholder="变更备注" aria-label="订单变更备注" />
          <button v-if="order.status === 'paid'" class="management-text-button" :disabled="busy" @click="move(order, 'producing')">开始制作</button>
          <button v-if="['paid', 'producing'].includes(order.status)" class="management-text-button" :disabled="busy" @click="move(order, 'delivered')">交付成片</button>
          <button v-if="['paid', 'producing'].includes(order.status)" class="management-text-button" :disabled="busy" @click="move(order, 'refunded')">标记退款</button>
          <span v-if="['pending', 'delivered', 'after_sale', 'refunded', 'cancelled'].includes(order.status)" class="muted">按状态机无需操作</span>
        </td>
      </tr></tbody>
    </table>
    <div v-if="!rows.length" class="empty-state">没有匹配的订单</div>
  </div>
  <div class="management-section-heading"><h2>支付流水对账</h2><span class="muted">共 {{ payments.data?.total ?? 0 }} 条</span></div>
  <LoadState :remote="payments" />
  <div v-if="!payments.loading && !payments.error" class="panel management-glass table-wrap management-table">
    <table><thead><tr><th>流水号</th><th>订单</th><th>金额</th><th>状态</th><th>对账</th></tr></thead>
      <tbody><tr v-for="payment in payments.data?.items || []" :key="payment.id">
        <td><div class="management-order"><div><strong>{{ payment.payment_no }}</strong><small>{{ payment.channel }} · {{ payment.fail_reason || payment.trade_no || '—' }}</small></div></div></td>
        <td class="muted">{{ payment.order_no || '#' + payment.order_id }}</td>
        <td>¥{{ Number(payment.amount).toFixed(2) }}</td>
        <td><span class="badge management-status">{{ payment.status_label }}</span></td>
        <td><template v-if="payment.can_confirm"><input v-model="notes['p' + payment.id]" class="management-inline-input" placeholder="对账备注" aria-label="支付对账备注" /><button class="management-text-button" :disabled="busy" @click="confirmPayment(payment, 'success')">确认收款</button><button class="management-text-button" :disabled="busy" @click="confirmPayment(payment, 'failed')">标记失败</button></template><span v-else class="muted">无需确认</span></td>
      </tr></tbody>
    </table>
    <div v-if="!payments.data?.items?.length" class="empty-state">暂无支付流水</div>
  </div>
</template>
