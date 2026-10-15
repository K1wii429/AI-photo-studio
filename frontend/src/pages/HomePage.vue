<script setup>
import {ref,onMounted,onBeforeUnmount} from 'vue'
import {Upload,LayoutGrid as Grid,Image as Picture,ArrowRight,ArrowUpRight as TopRight,ArrowDown,Pause as VideoPause,Play as VideoPlay,Layers as Files,ScanLine as Switch,SlidersHorizontal as Operation,Download} from 'lucide-vue-next'
import {createCarousel} from '../lib/heroCarousel.js'
const slide=ref(0),split=ref(50),playing=ref(true)
const heroShots=['/images/hero-reference.png','/images/portrait-landscape-v2.png','/images/graduation-landscape-v2.png']
const heroNames=['暗色棚拍肖像','暖光自然写真','校园毕业纪念']
import '../styles/hero-landscape.css'
const shots=['/images/hero-reference.png','/images/portrait-reference.png','/images/graduation-reference.png']
const styles=[['professional','professional-reference.png','职业形象','展现专业，自信的你'],['portrait','portrait-reference.png','自然写真','记录自然、真实的你'],['graduation','graduation-reference.png','毕业纪念','定格青春，珍藏此刻'],['avatar','avatar-reference.webp','自然头像','清爽亲和，适合个人主页']]
const steps=[[Upload,'上传照片','只需一张清晰的照片','开启创作'],[Grid,'选择风格','从多种风格中','找到你喜欢的'],[Picture,'生成与保存','比较并选出喜欢的作品','下载保存']]
let carousel,media
function apply(index){slide.value=index}
function setup(){carousel?.dispose();carousel=createCarousel({count:3,auto:playing.value&&!media.matches,onChange:apply});carousel.select(slide.value);carousel.start()}
function visibility(){if(document.hidden)carousel?.pause();else carousel?.resume()}
onMounted(()=>{media=matchMedia('(prefers-reduced-motion: reduce)');setup();media.addEventListener('change',setup);document.addEventListener('visibilitychange',visibility)})
onBeforeUnmount(()=>{carousel?.dispose();media?.removeEventListener('change',setup);document.removeEventListener('visibilitychange',visibility)})
function toggle(){playing.value=!playing.value;setup()}
function choose(index){carousel?.select(index)}
</script>
<template><main class="landing reference-landing">
 <section class="cinematic-hero landscape-hero" :class="{'motion-paused':!playing}" @focusin="carousel?.pause()" @focusout="carousel?.resume()">
 <div v-for="(img,i) in heroShots" :key="img" class="hero-scene" :class="['scene-'+i,{'is-active':slide===i}]" :aria-hidden="slide!==i"><img class="hero-still" :src="img" :alt="heroNames[i]" :fetchpriority="i===0?'high':'auto'" decoding="async"><div v-if="i<2" class="hero-environment" aria-hidden="true"/></div><div class="hero-vignette"/>
 <div class="hero-copy"><div class="hero-label">AI PORTRAIT STUDIO</div><h1>把真实的你，<br>拍成更多可能。</h1><p>职业照、写真、头像与毕业纪念，从一张照片开始。证件照在专用页面制作。</p><div class="hero-buttons"><RouterLink class="button primary" to="/studio">开始创作<TopRight/></RouterLink><RouterLink class="hero-text-link" to="/id-photo">制作证件照<TopRight/></RouterLink></div></div>
 <div class="hero-bottom"><div class="hero-pagination" @mouseenter="carousel?.pause()" @mouseleave="carousel?.resume()"><span>0{{slide+1}}<em> / 03</em></span><div><button v-for="(_,i) in heroShots" :key="i" :aria-label="'查看首页影像'+(i+1)" :aria-pressed="slide===i" @click="choose(i)"/></div></div><a href="#about" class="explore-down">向下探索<ArrowDown/></a><button class="video-toggle" :aria-label="playing?'暂停轮播与环境光':'播放轮播与环境光'" :aria-pressed="!playing" @click="toggle"><VideoPause v-if="playing"/><VideoPlay v-else/></button></div></section>
 <section id="about" class="brand-story content-width"><div class="story-visual"><img src="/images/portrait-reference.png" alt="暖光自然肖像作品"></div><div class="story-copy"><span class="section-overline"><b>01</b> / ABOUT THE STUDIO</span><h2>一张照片，开启你的影像可能。</h2><h3>为真实的你，探索不同的表达。</h3><p>AI照相馆，基于先进的图像生成技术，<br>让一张普通的照片，也能拥有多种风格与场景，<br>发现不一样的你。</p><div class="story-process"><div v-for="([icon,title,line,sub],i) in steps" :key="title"><span class="process-number">0{{i+1}}</span><div class="process-icon"><component :is="icon"/></div><h4>{{title}}</h4><p>{{line}}<br>{{sub}}</p><ArrowRight v-if="i<2" class="process-arrow"/></div></div></div></section>
 <section class="featured content-width"><div class="editorial-heading"><div><span class="section-overline"><b>02</b> / SELECTED STYLES</span><h2>为每一种身份，找到你的风格。</h2></div><RouterLink to="/styles" class="text-link">探索全部风格<TopRight/></RouterLink></div><div class="reference-style-grid"><RouterLink v-for="[key,img,title,copy] in styles" :key="key" :to="'/studio?category='+key" :class="'feature-photo style-'+key"><img :src="'/images/'+img" :alt="title+'摄影样张'"><div class="photo-shade"/><div class="style-caption"><h3>{{title}}</h3><p>{{copy}}</p></div><span class="photo-arrow"><ArrowRight/></span></RouterLink></div></section>
 <section class="reference-tools content-width"><span class="section-overline"><b>03</b> / CREATIVE TOOLS</span><h2>让创作，更简单。</h2><div class="reference-tool-grid">
 <RouterLink to="/studio" class="tool-card"><div class="tool-title"><Files/><h3>多方案探索</h3></div><p>从一张照片，开始不同创作，<br>发现更多可能。</p><div class="tool-demo variants-demo"><img v-for="(img,i) in shots" :key="img" :src="img" :alt="'创作方案示意'+(i+1)"></div></RouterLink>
 <article class="tool-card"><div class="tool-title"><Switch/><h3>前后对比</h3></div><p>左右滑动，直观看到变化，<br>选择最喜欢的效果。</p><div class="tool-demo comparison-demo"><img src="/images/portrait-reference.png" alt="调色后的照片示意"><div :style="{clipPath:`inset(0 ${100-split}% 0 0)`}"><img src="/images/portrait-reference.png" alt="原始照片示意"></div><span class="demo-split" :style="{left:split+'%'}">‹ ›</span><input v-model="split" type="range" min="5" max="95" aria-label="首页照片前后对比分界"></div></article>
 <RouterLink to="/works" class="tool-card"><div class="tool-title"><Operation/><h3>细节微调</h3></div><p>色彩、光影与构图，亲手掌握，<br>让效果更符合你的期待。</p><div class="tool-demo adjustment-demo"><img src="/images/hero-reference.png" alt="细节调色示意"><div class="mini-adjustments"><div v-for="(name,i) in ['亮度','对比度','暖色','清晰度']" :key="name"><span>{{name}}</span><i><b :style="{left:[48,60,33,43][i]+'%'}"/></i></div></div></div></RouterLink>
 <RouterLink to="/works" class="tool-card"><div class="tool-title"><Download/><h3>高清保存</h3></div><p>下载照片与带水印分享图，<br>保留每一份惊喜。</p><div class="tool-demo save-demo"><img src="/images/professional-reference.png" alt="高清保存示意"><span class="hd-tag">HD</span></div></RouterLink>
 </div></section>
 <section class="contact-finale"><img src="/images/closing-reference.png" alt="暖光男性侧面摄影肖像"><div class="contact-scrim"/><div class="contact-content content-width"><h2>下一张代表作，<br>从这里开始。</h2><p>用 AI 的方式，记录更真实、也更多面的你。</p><div><RouterLink to="/studio" class="button primary">开始创作<TopRight/></RouterLink><RouterLink to="/help" class="hero-text-link">联系我们<ArrowRight/></RouterLink></div></div></section>
</main></template>
