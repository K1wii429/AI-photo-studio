<script setup>
import { computed, ref } from 'vue';
import { useRemote } from '../../live/api';
import LoadState from './LoadState.vue';

// F36 操作审计日志与异常监控（成员D）
const levels = [['', '全部级别'], ['info', '普通'], ['warning', '告警'], ['error', '异常']];
const actions = [['', '全部操作'], ['order.create', '下单'], ['order.pay', '支付'], ['order.pay_failed', '支付异常'], ['order.deliver', '交付'], ['order.download', '交付下载'], ['after_sale.create', '提交售后'], ['after_sale.handle', '处理售后'], ['user.role_change', '角色变更'], ['user.active_change', '账号启停'], ['template.create', '新增模板'], ['template.update', '编辑模板'], ['template.toggle', '模板上下架'], ['template.delete', '删除模板'], ['template.upload', '上传封面'], ['work.review', '内容审核']];
const level = ref(''), action = ref(''), page = ref(1);
const query = computed(() => ['/admin/logs?page_size=50', `page=${page.value}`, level.value && 'level=' + level.value, action.value && 'action=' + action.value].filter(Boolean).join('&'));
const logs = useRemote(() => query.value);
const monitor = useRemote('/admin/monitor');
const items = computed(() => logs.data?.items || []);
const pages = computed(() => Math.max(1, Math.ceil((logs.data?.total || 0) / 50)));
function reset() { page.value = 1; }
</script>

<template>
  <LoadState :remote="monitor" />
  <div v-if="monitor.data" class="management-stats">
    <div class="management-stat management-glass"><span>失败生成任务</span><strong>{{ monitor.data.failed_tasks }}</strong><p>F39 任务状态为 failed</p></div>
    <div class="management-stat management-glass"><span>待确认支付</span><strong>{{ monitor.data.unknown_payments }}</strong><p>支付中 {{ monitor.data.pending_payments }}</p></div>
    <div class="management-stat management-glass"><span>未结售后</span><strong>{{ monitor.data.pending_after_sales }}</strong><p>含处理中工单</p></div>
    <div class="management-stat management-glass"><span>超时未支付</span><strong>{{ monitor.data.stale_pending_orders }}</strong><p>创建超过 24 小时</p></div>
  </div>
  <div class="toolbar management-toolbar">
    <select v-model="level" aria-label="日志级别筛选" @change="reset"><option v-for="[code, label] in levels" :key="code" :value="code">{{ label }}</option></select>
    <select v-model="action" aria-label="操作类型筛选" @change="reset"><option v-for="[code, label] in actions" :key="code" :value="code">{{ label }}</option></select>
    <span class="muted">共 {{ logs.data?.total ?? 0 }} 条 · 第 {{ page }} / {{ pages }} 页</span>
    <button class="management-text-button" :disabled="page <= 1" @click="page--">上一页</button>
    <button class="management-text-button" :disabled="page >= pages" @click="page++">下一页</button>
  </div>
  <LoadState :remote="logs" />
  <div v-if="!logs.loading && !logs.error" class="panel management-glass table-wrap management-table">
    <table><thead><tr><th>时间</th><th>操作者</th><th>操作</th><th>对象</th><th>级别</th></tr></thead>
      <tbody><tr v-for="entry in items" :key="entry.id">
        <td class="muted">{{ entry.created_at?.slice(0, 19).replace('T', ' ') || '—' }}</td>
        <td><div class="management-person"><div><strong>{{ entry.actor_name }}</strong><small>{{ entry.ip || '本机' }}</small></div></div></td>
        <td><div class="management-order"><div><strong>{{ entry.action }}</strong><small>{{ JSON.stringify(entry.detail) }}</small></div></div></td>
        <td class="muted">{{ entry.target_type }}{{ entry.target_id ? ' #' + entry.target_id : '' }}</td>
        <td><span class="badge management-status">{{ entry.level === 'warning' ? '告警' : entry.level === 'error' ? '异常' : '普通' }}</span></td>
      </tr></tbody>
    </table>
    <div v-if="!items.length" class="empty-state">没有匹配的操作日志</div>
  </div>
</template>
