<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { ArrowUpRight, LockKeyhole } from 'lucide-vue-next'
defineProps({ ready: Boolean })
const route = useRoute()
const label = computed(() => ({
  works: '我的作品', profile: '个人中心', orders: '我的订单', tasks:'创作任务'
}[route.path.split('/')[1]] || '私人空间'))
</script>
<template>
  <main class="page locked">
    <section>
      <p class="eyebrow"><LockKeyhole :size="17"/> 私人空间</p>
      <h1>{{ label }}</h1>
      <p class="muted" role="status">{{ready ? '登录后即可查看自己的照片、订单和个人资料。' : '正在恢复登录状态…'}}</p>
      <RouterLink v-if="ready" view-transition class="button primary" :to="{path:'/login',query:{next:route.fullPath}}">
        前往登录 <ArrowUpRight :size="18"/>
      </RouterLink>
    </section>
    <div aria-hidden="true" class="proof-stack">
      <img v-for="name in ['rim','sunlight','tide']" :key="name" :src="'/images/'+name+'.webp'" alt="">
    </div>
  </main>
</template>
<style scoped>
.locked { display:flex; gap:5%; align-items:center; justify-content:space-evenly; overflow:hidden }
h1 { margin-bottom:16px; font-weight:600 }
.eyebrow { display:flex; align-items:center; gap:10px }
.muted { margin-bottom:32px }
.proof-stack { position:relative; width:40%; display:grid; place-items:center; padding-block:54px; isolation:isolate }
.proof-stack img { grid-area:1/1; width:62%; aspect-ratio:.76; border:5px solid #e1e9f3; border-radius:14px; object-position:68% center; box-shadow:0 22px 52px #0004; transform:rotate(var(--angle,0deg)) translateX(var(--shift,0%)); transition:transform .6s var(--ease); animation:fan .65s var(--ease) }
.proof-stack img:first-child { --angle:-14deg; --shift:-24%; object-position:72% center }
.proof-stack img:nth-child(2) { --angle:14deg; --shift:24%; object-position:76% center }
.proof-stack:hover img:first-child { --shift:-32% }
.proof-stack:hover img:nth-child(2) { --shift:32% }
@keyframes fan { from { transform:scale(.94); opacity:0 } }
@media(max-width:810px) {
 .locked { flex-direction:column-reverse; justify-content:center; text-align:center; gap:16px }
 .proof-stack { width:min(76%,330px); padding-block:26px }
 .eyebrow { justify-content:center }
 .muted { font-size:14px; margin-bottom:22px }
}
</style>
