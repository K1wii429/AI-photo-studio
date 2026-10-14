<script setup>
import { computed } from 'vue';
import { useRoute } from 'vue-router';
import { Aperture, ShieldCheck } from 'lucide-vue-next';
import { session } from '../../live/api';
import { nav } from './managementData';
import AccessNotice from './AccessNotice.vue';
import AnalyticsSection from './AnalyticsSection.vue';
import ContentReviewSection from './ContentReviewSection.vue';
import DashboardSection from './DashboardSection.vue';
import LogsSection from './LogsSection.vue';
import OrderManagement from './OrderManagement.vue';
import TemplateManagement from './TemplateManagement.vue';
import UserManagement from './UserManagement.vue';

// F31–F36 后台管理端：所有分区都连接成员D 的真实接口，不再有示例数据
const sections = {
  dashboard: DashboardSection,
  users: UserManagement,
  templates: TemplateManagement,
  orders: OrderManagement,
  review: ContentReviewSection,
  analytics: AnalyticsSection,
  logs: LogsSection,
};
const route = useRoute();
const section = computed(() => nav.some(([id]) => id === route.params.section) ? route.params.section : 'dashboard');
const title = computed(() => nav.find(([id]) => id === section.value)[1]);
const active = computed(() => sections[section.value]);
</script>

<template>
  <main v-if="!session.ready" class="page"><p role="status">正在验证账户权限…</p></main>
  <AccessNotice v-else-if="!session.loggedIn || session.user?.role !== 'admin'" />
  <main v-else class="page management-page">
    <aside class="management-sidebar management-glass">
      <div class="management-workspace-label"><span /> STUDIO CONTROL</div>
      <div class="management-sidebar-brand"><Aperture :size="30" :stroke-width="1" /><h2>管理工作台</h2></div>
      <p class="management-sidebar-description">每一次创作背后，<br />都值得被认真照顾。</p>
      <nav aria-label="管理菜单">
        <RouterLink v-for="[id, label, Icon] in nav" :key="id" :to="id === 'dashboard' ? '/admin' : '/admin/' + id" :class="{ 'management-selected': section === id }">
          <component :is="Icon" :size="18" />{{ label }}
        </RouterLink>
      </nav>
      <div class="management-sidebar-note"><ShieldCheck :size="19" /><strong>已验证管理员权限</strong><p>用户、模板、订单、审核、统计与日志均来自服务端真实数据。</p></div>
    </aside>
    <section class="management-content">
      <div class="page-heading">
        <div><p class="eyebrow">WORKSPACE / {{ section.toUpperCase() }}</p><h1>{{ title }}</h1><p class="muted">集中管理，保持每一个细节清晰有序。</p></div>
        <span class="badge management-status">真实服务</span>
      </div>
      <component :is="active" :key="section" />
    </section>
  </main>
</template>
