<script setup>
import { computed, ref } from 'vue';
import { useRemote } from '../../live/api';
import { categories } from './managementData';
import LoadState from './LoadState.vue';

// F35 运营统计：用户、订单、作品等汇总与近 N 天趋势（成员D）
const days = ref(14);
const stats = useRemote(() => `/admin/stats?days=${days.value}`);
const orderLabels = { pending: '待支付', paid: '已支付', producing: '制作中', delivered: '已交付', after_sale: '售后中', refunded: '已退款', cancelled: '已取消' };
const paymentLabels = { created: '已创建', pending: '支付中', success: '支付成功', failed: '支付失败', unknown: '待确认' };
const reviewLabels = { none: '未送审', pending: '待审核', approved: '已通过', rejected: '已驳回' };

function series(map, labels) {
  const source = map || {};
  return Object.entries(source).map(([code, count]) => ({ label: labels?.[code] || categories[code] || code, count }));
}
function withWidths(list) {
  const max = Math.max(1, ...list.map(item => item.count));
  return list.map(item => ({ ...item, width: Math.round(item.count / max * 100) }));
}
const orderSeries = computed(() => withWidths(series(stats.data?.order_by_status, orderLabels)));
const paymentSeries = computed(() => withWidths(series(stats.data?.payment_by_status, paymentLabels)));
const categorySeries = computed(() => withWidths(series(stats.data?.work_by_category)));
const reviewSeries = computed(() => withWidths(series(stats.data?.work_by_review, reviewLabels)));
const trend = computed(() => withWidths((stats.data?.trend || []).map(point => ({ label: point.date.slice(5), count: point.orders, amount: point.amount }))));
</script>

<template>
  <div class="toolbar management-toolbar">
    <div class="segmented"><button v-for="value in [7, 14, 30]" :key="value" :class="{ active: days === value }" :aria-pressed="days === value" @click="days = value">近 {{ value }} 天</button></div>
    <span v-if="stats.data" class="muted">统计时间 {{ stats.data.generated_at.slice(0, 19).replace('T', ' ') }}</span>
  </div>
  <LoadState :remote="stats" />
  <template v-if="stats.data">
    <div class="management-stats">
      <div class="management-stat management-glass"><span>成交金额</span><strong>¥{{ Number(stats.data.revenue).toFixed(2) }}</strong><p>已退款 ¥{{ Number(stats.data.refunded_amount).toFixed(2) }}</p></div>
      <div class="management-stat management-glass"><span>已支付订单</span><strong>{{ stats.data.order_paid }}</strong><p>已交付 {{ stats.data.order_delivered }}</p></div>
      <div class="management-stat management-glass"><span>作品总数</span><strong>{{ stats.data.work_total }}</strong><p>待审核 {{ stats.data.work_by_review.pending || 0 }}</p></div>
      <div class="management-stat management-glass"><span>售后工单</span><strong>{{ stats.data.after_sale_total }}</strong><p>未结 {{ stats.data.after_sale_pending }}</p></div>
    </div>
    <div class="management-dashboard-grid">
      <section class="panel management-glass management-chart">
        <h2>订单量趋势</h2><p class="muted">按订单创建时间统计，仅已取消订单不计成交额。</p>
        <div v-for="point in trend" :key="point.label" class="management-bar-row"><span>{{ point.label }}</span><div class="management-bar-track"><div :style="{ width: point.width + '%' }" /></div><strong>{{ point.count }}</strong></div>
      </section>
      <section class="panel management-glass management-chart">
        <h2>订单状态分布</h2><p class="muted">共 {{ stats.data.order_total }} 笔订单。</p>
        <div v-for="item in orderSeries" :key="item.label" class="management-bar-row"><span>{{ item.label }}</span><div class="management-bar-track"><div :style="{ width: item.width + '%' }" /></div><strong>{{ item.count }}</strong></div>
      </section>
      <section class="panel management-glass management-chart">
        <h2>支付结果分布</h2><p class="muted">共 {{ stats.data.payment_total }} 条支付流水。</p>
        <div v-for="item in paymentSeries" :key="item.label" class="management-bar-row"><span>{{ item.label }}</span><div class="management-bar-track"><div :style="{ width: item.width + '%' }" /></div><strong>{{ item.count }}</strong></div>
      </section>
      <section class="panel management-glass management-chart">
        <h2>作品分类与审核</h2><p class="muted">共 {{ stats.data.work_total }} 件作品。</p>
        <div v-for="item in categorySeries" :key="'c' + item.label" class="management-bar-row"><span>{{ item.label }}</span><div class="management-bar-track"><div :style="{ width: item.width + '%' }" /></div><strong>{{ item.count }}</strong></div>
        <div v-for="item in reviewSeries" :key="'r' + item.label" class="management-bar-row"><span>审核 · {{ item.label }}</span><div class="management-bar-track"><div :style="{ width: item.width + '%' }" /></div><strong>{{ item.count }}</strong></div>
      </section>
      <section class="panel management-glass management-chart">
        <h2>用户与内容</h2>
        <div class="management-metric-row"><span>用户总数</span><strong>{{ stats.data.user_total }}</strong></div>
        <div v-for="(count, role) in stats.data.user_by_role" :key="role" class="management-metric-row"><span>角色 · {{ role === 'admin' ? '管理员' : role === 'staff' ? '工作人员' : '普通用户' }}</span><strong>{{ count }}</strong></div>
        <div class="management-metric-row"><span>启用 / 停用</span><strong>{{ stats.data.user_active }} / {{ stats.data.user_disabled }}</strong></div>
        <div class="management-metric-row"><span>原始照片</span><strong>{{ stats.data.photo_total }}</strong></div>
        <div class="management-metric-row"><span>生成任务（失败）</span><strong>{{ stats.data.task_total }}（{{ stats.data.task_failed }}）</strong></div>
      </section>
    </div>
  </template>
</template>
