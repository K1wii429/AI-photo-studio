<script setup>
import { ArrowUpRight, ShieldCheck, Images } from 'lucide-vue-next';
import { demoOrders, MOCK } from './managementData';
import MockButton from './MockButton.vue';
import ManagementMockNotice from './ManagementMockNotice.vue';

defineProps({ section: { type: String, required: true } });
const reviews = [
  { id: 1, title: '毕业照风格审核', img: '/images/graduation-reference.png' },
  { id: 2, title: '职业照作品审核', img: '/images/professional-reference.png' },
];
const stats = [{ title: '示例用户', value: 3 }, { title: '示例订单', value: 2 }, { title: '示例金额', value: '¥88' }, { title: '示例待审核', value: 2 }];
</script>

<template>
  <ManagementMockNotice />
  <div v-if="section === 'orders'" class="panel management-glass table-wrap management-table">
    <table><thead><tr><th>订单 / 作品</th><th>金额</th><th>状态</th><th>操作</th></tr></thead>
      <tbody><tr v-for="order in demoOrders" :key="order.id">
        <td><div class="management-order"><img :src="order.img" :alt="order.title" /><div><strong>{{ order.title }}</strong><small>{{ order.id }} · 示例</small></div></div></td>
        <td>¥{{ order.price }}</td><td><span class="badge management-status">{{ order.status }}</span></td><td><MockButton label="支付 / 制作 / 交付 / 退款" /></td>
      </tr></tbody>
    </table>
  </div>
  <div v-else-if="section === 'review'" class="management-review-grid">
    <article v-for="item in reviews" :key="item.id" class="panel management-glass management-review-card">
      <img :src="item.img" :alt="item.title" /><div><span class="badge management-status">待审核 · 示例</span><h2>{{ item.title }}</h2><p class="muted">检查内容是否符合风格描述、肖像清晰度与使用规范。</p><MockButton label="通过审核" /><br /><MockButton label="驳回" /></div>
    </article>
  </div>
  <template v-else-if="section === 'logs'">
    <MockButton label="导出操作日志" />
    <div class="panel management-glass table-wrap management-table"><table><thead><tr><th>时间</th><th>操作者</th><th>操作记录</th></tr></thead><tbody><tr><td>示例时间</td><td>演示系统</td><td>载入示例数据（不记录真实操作）</td></tr></tbody></table></div>
  </template>
  <template v-else>
    <div class="management-stats"><div v-for="item in stats" :key="item.title" class="management-stat"><span>{{ item.title }}</span><strong>{{ item.value }}</strong><p>{{ MOCK }}</p></div></div>
    <div v-if="section === 'analytics'" class="management-dashboard-grid">
      <section v-for="title in ['订单状态分布', '风格偏好']" :key="title" class="panel management-glass management-chart">
        <h2>{{ title }}</h2><p class="muted">示例图表 · {{ MOCK }}</p>
        <div v-for="label in ['职业照', '写真']" :key="label" class="management-bar-row"><span>{{ label }}</span><div class="management-bar-track"><div style="width: 50%" /></div><strong>1</strong></div>
      </section>
    </div>
    <div v-else class="management-dashboard-grid">
      <section class="panel management-glass">
        <div class="management-section-heading"><h2>最近订单 · 示例</h2><RouterLink to="/admin/orders">查看全部 <ArrowUpRight :size="15" /></RouterLink></div>
        <div v-for="order in demoOrders" :key="order.id" class="management-activity-row"><img :src="order.img" :alt="order.title" /><div><strong>{{ order.title }}</strong><p>{{ order.id }}</p></div><span class="badge management-status">{{ order.status }}</span></div>
      </section>
      <section class="panel management-glass">
        <div class="management-section-heading"><h2>工作待办 · 示例</h2></div>
        <RouterLink to="/admin/review" class="management-todo"><span><ShieldCheck :size="19" />内容等待审核</span><strong>2</strong></RouterLink>
        <RouterLink to="/admin/templates" class="management-todo"><span><Images :size="19" />进入真实模板管理</span><ArrowUpRight :size="15" /></RouterLink>
        <p class="management-quiet-note">此概览尚无统计接口，展示示例数字：{{ MOCK }}。</p>
      </section>
    </div>
  </template>
</template>
