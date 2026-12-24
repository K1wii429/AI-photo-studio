<script setup>
import { computed, nextTick, onMounted, onBeforeUnmount, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ArrowUpRight, CircleHelp, Menu, UserRound, X } from 'lucide-vue-next'
import { session, refreshSession } from './live/api'
import SupportWidget from './components/SupportWidget.vue'

const route = useRoute()
const nav = [['/', '首页'], ['/styles', '风格探索'], ['/id-photo', '证件照'], ['/studio', '创作工作台'], ['/tools', '人像精修'], ['/works', '我的作品']]
const more = [['/tasks', '创作任务'], ['/orders', '我的订单'], ['/profile', '个人中心'], ['/help', '帮助与隐私']]
const active = computed(() => nav.findIndex(([path]) => path === route.path ||
  (path === '/tools' && route.path === '/photo-tools') ||
  (path === '/studio' && /^\/(tasks|editor)(\/|$)/.test(route.path)) ||
  (path === '/works' && route.path.startsWith('/works/'))))
const page = ref()
const accountLink = computed(() => {
  if (session.loggedIn) return '/profile'
  if (route.path === '/' || route.path === '/login') return '/login'
  if (route.path === '/studio' && page.value?.loginLink) return page.value.loginLink
  return {path:'/login',query:{next:route.fullPath}}
})
const menu = ref(false)
const trigger = ref()
const header = ref()
const scrolled = ref(false)
const onScroll = () => { scrolled.value = window.scrollY > 32 }

function dismiss(event) {
  if (!menu.value) return
  if (event.key === 'Escape') {
    menu.value = false
    trigger.value?.focus()
  } else if (!header.value?.contains(event.target)) menu.value = false
}

const motionPreference = matchMedia('(prefers-reduced-motion: reduce)')
function highlight({ target, clientX, clientY }) {
  const el = target.closest('.lens, .button')
  if (!el || motionPreference.matches) return
  const rect = el.getBoundingClientRect()
  el.style.setProperty('--light-x', (clientX - rect.left) + 'px')
  el.style.setProperty('--light-y', (clientY - rect.top) + 'px')
}
watch(() => route.fullPath, async () => {
  menu.value = false
  window.scrollTo({top: 0, behavior: 'instant'})
  await nextTick()
  const main = document.querySelector('#app main')
  if (main) {
    main.tabIndex = -1
    main.focus({preventScroll:true})
  }
})
onMounted(() => {
  refreshSession().catch(() => {})
  onScroll()
  window.addEventListener('scroll', onScroll, { passive: true })
  document.addEventListener('pointerdown', dismiss)
  document.addEventListener('focusin', dismiss)
})
onBeforeUnmount(() => {
  window.removeEventListener('scroll', onScroll)
  document.removeEventListener('pointerdown', dismiss)
  document.removeEventListener('focusin', dismiss)
})
</script>

<template>
  <div class="app" :class="route.path === '/' ? 'is-home' : 'is-tool'" @pointermove.passive="highlight">
    <img v-if="route.path !== '/'" class="ambient-photo" src="/images/tide.webp" alt="">
    <header ref="header" class="mast" :class="{ scrolled, expanded: menu }" @keydown.esc="dismiss">
      <RouterLink view-transition class="wordmark" to="/"><img src="/favicon.svg" alt="">AI 照相馆</RouterLink>
      <nav class="lens top-links" aria-label="主导航">
        <span class="nav-focus" :style="{ '--index': Math.max(0,active), opacity: active < 0 ? 0 : 1 }"/>
        <RouterLink view-transition v-for="([to, title], i) in nav" :key="to" :to="to" :class="{ current: active === i }">{{ title }}</RouterLink>
      </nav>
      <div class="account">
        <RouterLink view-transition to="/help" class="help-link" aria-label="帮助与隐私" title="帮助与隐私"><CircleHelp :size="21"/></RouterLink>
        <RouterLink view-transition class="lens account-link" :to="accountLink">
          <UserRound :size="17"/><span>{{ session.user?.display_name || session.user?.username || (session.loggedIn ? '个人中心' : '登录') }}</span>
        </RouterLink>
        <button ref="trigger" class="lens menu-switch" :aria-label="menu ? '关闭导航' : '展开导航'"
          :aria-expanded="menu" aria-controls="compact-nav" @click="menu = !menu"><X v-if="menu"/><Menu v-else/></button>
      </div>
      <Transition name="unfold">
        <nav v-if="menu" id="compact-nav" class="lens compact-links" aria-label="移动导航">
          <RouterLink view-transition v-for="[to, title] in [...nav, ...more]" :key="to" :to="to" @click="menu=false">{{ title }}<ArrowUpRight :size="16"/></RouterLink>
        </nav>
      </Transition>
    </header>
    <RouterView v-slot="{ Component }">
      <component :is="Component" ref="page" :key="route.fullPath"/>
    </RouterView>
    <footer class="site-footer">
      <RouterLink view-transition class="wordmark" to="/"><img src="/favicon.svg" alt="">AI 照相馆</RouterLink>
      <RouterLink view-transition v-for="[to,title] in more" :key="to" :to="to">{{ title }}</RouterLink>
      <RouterLink view-transition v-if="session.user?.role==='admin'" to="/admin">管理中心</RouterLink>
      <RouterLink view-transition v-if="['admin','staff'].includes(session.user?.role)" to="/staff">工作人员中心</RouterLink>
    </footer>
    <SupportWidget />
  </div>
</template>
