<script setup>
import { computed, ref, onMounted, onBeforeUnmount, watch } from 'vue'
import {
  ArrowUpRight, ArrowRight, ChevronDown, ChevronLeft, ChevronRight, LayoutGrid,
  Pause, Play, ScanLine, Sparkles, ContactRound, SlidersHorizontal, Images, Camera
} from 'lucide-vue-next'
import { createCarousel } from '../lib/heroCarousel'
import { slides, createWith, looks } from '../lib/looks'
import LightRoom from '../components/LightRoom.vue'
import '../styles/home.css'

const gallery = [
  ['business','职业形象'], ['sunlight','自然写真'],
  ['campus','毕业纪念'], ['rim','个性头像']
].map(([id,name]) => ({name,look:looks.find(item=>item.id===id)}))
const shortcuts = [
  [ContactRound, '证件照', '选择尺寸、底色与排版', '/studio?category=idphoto'],
  [Camera, '拍照与质检', '检查光线、姿态与构图', '/studio'],
  [SlidersHorizontal, '照片精修', '调整肤色、光线与背景', '/tools'],
  [Images, '我的作品', '比较方案，保存与下载', '/works']
]
const hero = ref()
const active = ref(0)
const shutterFlash = ref(false)
let shutterTimer = 0
const shot = computed(() => slides[active.value])
const media = matchMedia('(prefers-reduced-motion: reduce)')
const playing = ref(!media.matches)
const inView = ref(true)
const visible = ref(!document.hidden)
const focusing = ref(false)
const filmstrip = ref()
function step(event,offset) {
  const buttons = Array.from(filmstrip.value.querySelectorAll('button'))
  const index = buttons.indexOf(event.target)
  navigate((index < 0 ? active.value : index) + offset)
  if (index >= 0) buttons[active.value].focus({preventScroll:true})
}
const hovering = ref(false)
const cycling = computed(() => playing.value && visible.value && inView.value && !hovering.value && !focusing.value)
const carousel = createCarousel({
  count: slides.length, interval: 9500, onChange(index) { active.value = index }
})
const navigate = index => {
  playing.value = false
  carousel.select((index + slides.length) % slides.length)
}
function scrollToCollection() {
  const section = document.getElementById('collection')
  section.focus({ preventScroll:true })
  section.scrollIntoView({behavior:media.matches?'instant':'smooth'})
}
const sync = () => { visible.value = !document.hidden }
const motion = () => { playing.value = !media.matches }
const togglePlay = () => { playing.value = !playing.value }
watch(active, () => {
  if (media.matches) return
  shutterFlash.value = false
  clearTimeout(shutterTimer)
  requestAnimationFrame(() => {
    shutterFlash.value = true
    shutterTimer = setTimeout(() => { shutterFlash.value = false }, 520)
  })
})
watch(cycling, value => value ? carousel.resume() : carousel.pause(), { immediate:true })
let observer, touchStart
function swipe(e) {
  if (!touchStart || e.changedTouches.length !== 1) return
  const dx = e.changedTouches[0].clientX - touchStart.clientX
  const dy = e.changedTouches[0].clientY - touchStart.clientY
  touchStart = null
  if (Math.abs(dx) > 50 && Math.abs(dx) > 1.6 * Math.abs(dy)) navigate(active.value + (dx < 0 ? 1 : -1))
}
onMounted(() => {
  observer = new IntersectionObserver(([entry]) => { inView.value = entry.isIntersecting }, { threshold:.1 })
  observer.observe(hero.value)
  media.addEventListener('change', motion)
  document.addEventListener('visibilitychange', sync)
})
onBeforeUnmount(() => {
  clearTimeout(shutterTimer)
  carousel.dispose()
  observer?.disconnect()
  media.removeEventListener('change', motion)
  document.removeEventListener('visibilitychange', sync)
})
</script>

<template>
  <main class="showcase">
    <section ref="hero" class="viewfinder" aria-label="精选人像样片" aria-roledescription="轮播"
      @keydown.left.prevent="step($event,-1)" @keydown.right.prevent="step($event,1)"
      @touchstart.passive="touchStart = $event.touches.length === 1 ? $event.touches[0] : null"
      @touchend.passive="swipe" @touchcancel="touchStart = null">
      <div :class="['exposures',{sunlit:['sunlight','campus'].includes(shot.id), developing:shutterFlash}]">
        <img v-for="(item,index) in slides" :key="item.id" :class="{ exposed: index === active }"
          :alt="item.name + '摄影样片'" :aria-hidden="index !== active"
          :fetchpriority="index === 0 ? 'high' : 'low'" :src="item.image"
          :style="{ '--subject': item.position }">
        <span class="shutter-veil" aria-hidden="true" />
      </div>
      <div class="headline">
        <h1 class="kinetic-title">
          <span class="line-mask"><span class="line-inner">一张照片，</span></span>
          <span class="line-mask"><span class="line-inner delay">万种可能<em class="amber-dot">。</em></span></span>
        </h1>
        <p>从职业形象到电影写真，用 AI 发现更多面的你。</p>
        <div class="entry" @pointerenter="hovering=$event.pointerType==='mouse'" @pointerleave="hovering=false"
          @focusin="focusing=true" @focusout="focusing=false">
          <RouterLink view-transition class="button primary" :to="createWith(shot)">
            <Sparkles :size="20" :stroke-width="1.8"/>开始创作<ArrowUpRight class="go" :size="19"/>
          </RouterLink>
          <RouterLink view-transition class="lens see-looks" to="/styles"><LayoutGrid :size="18"/>探索风格</RouterLink>
        </div>
      </div>
      <div class="deck">
        <div class="transport">
          <button class="lens" aria-label="上一张样片" @click="navigate(active - 1)"><ChevronLeft/></button>
          <button class="lens" aria-label="下一张样片" @click="navigate(active + 1)"><ChevronRight/></button>
          <div class="reel-index"><b>0{{ active+1 }}</b><i><span :style="{width: ((active+1)/slides.length)*100+'%'}"/></i>0{{ slides.length }}</div>
          <button class="transport-play" :aria-label="playing ? '暂停轮播' : '播放轮播'" @click="togglePlay">
            <Pause v-if="playing" :size="16" fill="currentColor"/><Play v-else :size="16" fill="currentColor"/>
          </button>
        </div>
        <a class="descend" href="#collection" @click.prevent="scrollToCollection" aria-label="向下浏览摄影风格"><ChevronDown :size="22"/></a>
        <div class="contact-sheet" @pointerenter="hovering=$event.pointerType==='mouse'" @pointerleave="hovering=false">
          <span class="shot-title" :aria-live="playing ? 'off' : 'polite'">
            <ScanLine :size="17"/><span :key="shot.id">{{ shot.name }}</span>
          </span>
          <div ref="filmstrip" class="negatives" @focusin="focusing=true" @focusout="focusing=false">
            <button v-for="(item,index) in slides" :key="item.id" :aria-label="'切换样片：'+item.name"
              :aria-pressed="active===index" :title="item.name" @click="navigate(index)">
              <img :src="item.image" :style="{objectPosition:item.position+' center'}" alt="">
            </button>
          </div>
        </div>
      </div>
    </section>
    <section id="collection" tabindex="-1" class="collection wrap">
      <div class="section-title">
        <h2>选择你的风格</h2>
        <RouterLink view-transition to="/styles">全部风格 <ArrowUpRight :size="19"/></RouterLink>
      </div>
      <div class="print-row">
        <RouterLink view-transition v-for="{look,name} in gallery" :key="look.id" class="print" :to="createWith(look)">
          <img :src="look.image" :alt="look.name+'样片'" :style="{objectPosition:look.position+' center'}" loading="lazy">
          <h3>{{ name }}</h3><span class="lens"><ArrowUpRight :size="19"/></span>
        </RouterLink>
      </div>
    </section>
    <LightRoom/>
    <section class="wrap quick-tools" aria-label="常用工具">
      <RouterLink view-transition v-for="[icon,title,desc,to] in shortcuts" :key="title" :to="to">
        <component :is="icon" :size="24"/><div><h3>{{ title }}</h3><span>{{ desc }}</span></div><ArrowRight :size="18"/>
      </RouterLink>
    </section>
  </main>
</template>
