<script setup>
import {ref,onMounted,onBeforeUnmount,watch} from 'vue'
import {useRoute} from 'vue-router'
import {Aperture,ArrowUpRight,Menu,X} from 'lucide-vue-next'
import {session,refreshSession} from './live/api'
const route=useRoute(),menu=ref(false),scrolled=ref(false)
const onScroll=()=>scrolled.value=window.scrollY>60
watch(()=>route.fullPath,()=>{menu.value=false;window.scrollTo(0,0)})
onMounted(()=>{refreshSession().catch(()=>{});window.addEventListener('scroll',onScroll,{passive:true})})
onBeforeUnmount(()=>window.removeEventListener('scroll',onScroll))
</script>
<template><div class="app" :class="route.path==='/'?'is-home':'is-tool'"><img class="ambient-photo" src="/images/hero-reference.png" alt=""><header class="navigation" :class="{scrolled}"><div class="navigation-glass vue-glass"><RouterLink class="brand" to="/"><Aperture :size="26"/><span>AI照相馆<small>AI PHOTO STUDIO</small></span></RouterLink><nav aria-label="主导航"><RouterLink to="/">首页</RouterLink><RouterLink to="/styles">风格探索</RouterLink><RouterLink to="/studio">创作工作台</RouterLink><RouterLink to="/works">我的作品</RouterLink></nav><div class="nav-actions"><RouterLink class="nav-contact" to="/help">联系我们<ArrowUpRight :size="14"/></RouterLink><RouterLink class="nav-profile" :to="session.loggedIn?'/profile':'/login'">{{session.user?.display_name||session.user?.username||'登录'}}</RouterLink><button class="mobile-menu" :aria-label="menu?'关闭导航':'展开导航'" :aria-expanded="menu" @click="menu=!menu"><X v-if="menu"/><Menu v-else/></button></div></div><div v-if="menu" class="mobile-nav panel"><RouterLink v-for="[to,title] in [['/','首页'],['/styles','风格探索'],['/studio','创作工作台'],['/works','我的作品'],['/orders','我的订单'],['/profile','个人中心'],['/help','联系我们']]" :key="to" :to="to">{{title}}<ArrowUpRight :size="16"/></RouterLink></div></header><RouterView :key="route.fullPath"/><footer class="site-footer"><RouterLink class="brand" to="/"><Aperture :size="20"/>AI照相馆</RouterLink><p>记录真实，也探索可能。</p><RouterLink to="/orders">我的订单</RouterLink><RouterLink to="/profile">个人中心</RouterLink><RouterLink to="/help">帮助与隐私</RouterLink><RouterLink v-if="session.user?.role==='admin'" to="/admin">管理中心</RouterLink><RouterLink v-if="['admin','staff'].includes(session.user?.role)" to="/staff">工作人员中心</RouterLink></footer></div></template>
