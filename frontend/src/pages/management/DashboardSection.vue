<script setup>
import { computed } from 'vue';
import { ArrowUpRight, ShieldCheck } from 'lucide-vue-next';
import { useRemote } from '../../live/api';
import LoadState from './LoadState.vue';

// F35 运营统计 + F36 异常监控（成员D）
const stats = useRemote('/admin/stats?days=14');
const monitor = useRemote('/admin/monitor');

const cards = computed(() => {
  const s = stats.data;
  if (!s) return [];
  return [
    { title: '用户总数', value: s.user_total, note: `启用 ${s.user_active} · 停用 ${s.user_disabled}` },
    { title: '订单总数', value: s.order_total, note: `已交付 ${s.order_delivered} · 售后中 ${s.order_by_status.after_sale || 0}` },
    { title: '作品总数', value: s.work_total, note: `照片 ${s.photo_total} · 任务 ${s.task_total}` },
    { title: '成交金额', value: '¥' + Number(s.revenue).toFixed(2), note: `已退款 ¥${Number(s.refunded_amount).toFixed(2)}` },
  ];
});
const todos = computed(() => {
  const m = monitor.data;
  if (!m) return [];
  return [
    { to: '/admin/orders', label: '待对账支付流水', count: m.unknown_payments + m.pending_payments },
    { to: '/admin/after-sales', label: '待处理售后工单', count: m.pending_after_sales },
    { to: '/admin/review', label: '被驳回的生成内容', count: m.rejected_works },
    { to: '/admin/logs', label: '失败生成任务', count: m.failed_tasks },
  ];
});
</script>

<template>
  <LoadState :remote="stats" />
  <LoadState :remote="monitor" />
  <div v-if="stats.data" class="management-stats">
    <div v-for="item in cards" :key="item.title" class="management-stat management-glass"><span>{{ item.title }}</span><strong>{{ item.value }}</strong><p>{{ item.note }}</p></div>
  </div>
  <div class="management-dashboard-grid">
    <section class="panel management-glass">
      <div class="management-section-heading"><h2>待办概览</h2><RouterLink to="/staff">工作人员中心 <ArrowUpRight :size="15" /></RouterLink></div>
      <RouterLink v-for="item in todos" :key="item.label" class="management-todo" :to="item.to"><span><ShieldCheck :size="19" />{{ item.label }}</span><strong>{{ item.count }}</strong></RouterLink>
      <p v-if="monitor.data" class="management-quiet-note">超时未支付（24 小时以上）订单：{{ monitor.data.stale_pending_orders }} 笔。</p>
    </section>
    <section class="panel management-glass">
      <div class="management-section-heading"><h2>近期告警</h2><RouterLink to="/admin/logs">全部日志 <ArrowUpRight :size="15" /></RouterLink></div>
      <div v-for="entry in monitor.data?.recent_errors || []" :key="entry.id" class="management-activity-row">
        <div><strong>{{ entry.action }}</strong><p>{{ entry.actor_name }} · {{ entry.created_at?.slice(0, 19).replace('T', ' ') }}</p></div>
        <span class="badge management-status">{{ entry.level === 'error' ? '异常' : '告警' }}</span>
      </div>
      <p v-if="!monitor.data?.recent_errors?.length" class="management-quiet-note">暂无告警记录。</p>
    </section>
  </div>
</template>
