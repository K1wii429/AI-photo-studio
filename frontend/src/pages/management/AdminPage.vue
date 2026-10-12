<script setup>
import { computed } from 'vue';
import { useRoute } from 'vue-router';
import { Aperture, ShieldCheck } from 'lucide-vue-next';
import { session } from '../../live/api';
import { nav, MOCK } from './managementData';
import AccessNotice from './AccessNotice.vue';
import UserManagement from './UserManagement.vue';
import TemplateManagement from './TemplateManagement.vue';
import MockAdminSection from './MockAdminSection.vue';

const route = useRoute();
const section = computed(() => nav.some(([id]) => id === route.params.section) ? route.params.section : 'dashboard');
const title = computed(() => nav.find(([id]) => id === section.value)[1]);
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
      <div class="management-sidebar-note"><ShieldCheck :size="19" /><strong>已验证管理员权限</strong><p>模板与用户列表连接真实服务。其余页面明确标记为 Mock。</p></div>
    </aside>
    <section class="management-content">
      <div class="page-heading">
        <div><p class="eyebrow">WORKSPACE / {{ section.toUpperCase() }}</p><h1>{{ title }}</h1><p class="muted">集中管理，保持每一个细节清晰有序。</p></div>
        <span class="badge management-demo">{{ ['templates', 'users'].includes(section) ? '真实服务' : MOCK }}</span>
      </div>
      <TemplateManagement v-if="section === 'templates'" />
      <UserManagement v-else-if="section === 'users'" />
      <MockAdminSection v-else :key="section" :section="section" />
    </section>
  </main>
</template>
