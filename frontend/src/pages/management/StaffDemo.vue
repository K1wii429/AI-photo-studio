<script setup>
import { computed, ref } from 'vue';
import { Clock3, ClipboardCheck, PackageCheck, ArrowUpRight } from 'lucide-vue-next';
import { demoOrders, MOCK } from './managementData';
import ManagementMockNotice from './ManagementMockNotice.vue';

const orders = ref(demoOrders.map(order => ({ ...order })));
const selected = ref(null), search = ref(''), filter = ref('全部'), checks = ref({});
const active = computed(() => orders.value.find(order => order.id === selected.value));
const checklist = computed(() => checks.value[selected.value] || [false, false, false]);
const ready = computed(() => checklist.value.every(Boolean));
const filteredOrders = computed(() => orders.value.filter(order => (order.title + order.id).includes(search.value) && (filter.value === '全部' || order.status === filter.value)));
const stats = [{ status: '制作中', Icon: Clock3 }, { status: '待交付', Icon: ClipboardCheck }, { status: '已交付', Icon: PackageCheck }];
const qualityLabels = ['画面清晰，人物细节完整', '尺寸与订单要求一致', '作品风格与订单内容一致'];
function setCheck(index, checked) {
  if (!selected.value) return;
  checks.value = { ...checks.value, [selected.value]: checklist.value.map((value, i) => i === index ? checked : value) };
}
function progress(status) {
  if (!active.value) return;
  if ((status === '待交付' || status === '已交付') && !ready.value) return;
  orders.value = orders.value.map(order => order.id === selected.value ? { ...order, status } : order);
}
</script>

<template>
  <main class="page production-page">
    <div class="page-heading"><div><p class="eyebrow">STUDIO / PRODUCTION DESK</p><h1>每一张，都认真对待。</h1><p class="muted">从制作到交付，让好作品顺利抵达。</p></div><span class="badge management-demo">{{ MOCK }}</span></div>
    <ManagementMockNotice />
    <div class="production-stats"><div v-for="{ status, Icon } in stats" :key="status" class="management-glass"><component :is="Icon" :size="20" /><span>{{ status }} · 示例</span><strong>{{ orders.filter(order => order.status === status).length }}</strong></div></div>
    <div class="production-layout">
      <section class="panel management-glass production-queue">
        <div class="management-section-heading"><h2>示例订单队列</h2></div>
        <div class="production-toolbar"><input v-model="search" placeholder="搜索示例订单" aria-label="搜索示例订单" /><select v-model="filter" aria-label="筛选示例订单"><option>全部</option><option v-for="status in ['已支付', '制作中', '待交付', '已交付']" :key="status">{{ status }}</option></select></div>
        <button v-for="order in filteredOrders" :key="order.id" class="production-queue-item" :class="{ 'production-selected': selected === order.id }" @click="selected = order.id" :aria-pressed="selected === order.id">
          <img :src="order.img" :alt="order.title" /><div><span class="badge management-status">{{ order.status }}</span><h3>{{ order.title }}</h3><p>{{ order.id }}</p><small>{{ order.createdAt }}<span>¥{{ order.price }}</span></small></div><ArrowUpRight :size="17" />
        </button>
      </section>
      <section class="panel management-glass production-detail">
        <template v-if="active">
          <div class="management-section-heading"><h2>制作详情 · 示例</h2><span class="badge management-status">{{ active.status }}</span></div>
          <div class="production-preview"><img :src="active.img" :alt="active.title" /><div><h3>{{ active.title }}</h3><p class="muted">{{ active.id }}</p><dl><div><dt>交付内容</dt><dd>高清数字作品 · 示例</dd></div><div><dt>制作标准</dt><dd>清晰自然 · 保留人物特征</dd></div></dl></div></div>
          <div class="production-workflow"><div v-for="(label, i) in ['制作', '质检', '交付']" :key="label"><span>0{{ i + 1 }}</span>{{ label }}</div></div>
          <div v-if="['制作中', '待交付'].includes(active.status)" class="production-quality">
            <div class="management-section-heading"><h2>示例质量检查</h2><span class="muted">{{ checklist.filter(Boolean).length }} / 3</span></div>
            <label v-for="(label, i) in qualityLabels" :key="label" class="production-check"><input type="checkbox" :checked="checklist[i]" @change="setCheck(i, $event.target.checked)" /><span>{{ label }}</span></label>
            <p class="muted">质检确认：{{ MOCK }}</p>
          </div>
          <div class="production-actions">
            <button v-if="active.status === '已支付'" class="button primary" @click="progress('制作中')">模拟开始制作 · {{ MOCK }}</button>
            <button v-if="active.status === '制作中'" class="button primary" :disabled="!ready" @click="progress('待交付')">模拟质检完成 · {{ MOCK }}</button>
            <button v-if="active.status === '待交付'" class="button primary" :disabled="!ready" @click="progress('已交付')">模拟交付 · {{ MOCK }}</button>
            <p v-if="active.status === '已交付'" class="production-complete">示例状态已交付 · {{ MOCK }}</p>
          </div>
          <p class="management-demo-note production-disclaimer muted">{{ MOCK }}。操作只改变本页独立示例状态；刷新后恢复，不发送文件或通知。</p>
        </template>
        <div v-else class="production-placeholder"><div><ClipboardCheck :size="35" :stroke-width="1" /></div><p class="eyebrow">CRAFTED WITH CARE</p><h2>选择一笔示例订单，开始工作。</h2><p class="muted">{{ MOCK }}</p></div>
      </section>
    </div>
  </main>
</template>
