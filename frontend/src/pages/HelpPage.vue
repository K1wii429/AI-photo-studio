<script setup>
import { ArrowUpRight, ShieldCheck, SlidersHorizontal, Images, CreditCard, Sun } from 'lucide-vue-next'
import MockNotice from '../live/MockNotice.vue'
const topics = [
  [ShieldCheck,'照片与隐私','选择照片时，浏览器先在本机预览。确认授权并提交质检后，文件会发送到照相馆服务。开启摄像头会将预览帧发送到本机服务用于取景引导。选择云端生成时，模型服务也会收到照片。私人作品需要登录本人账号才能访问。'],
  [Sun,'光影实验室','在首页下方拖动光源，或选中光源后按方向键微调。选好光色与强度，点击「用这束光创作」，工作台会把光线方向、强弱和颜色写入风格描述。样片只是浏览器里的模拟效果。'],
  [SlidersHorizontal,'风格与模板','文字预设会填入可编辑的风格描述。参考模板由照相馆提供，生成时可参考服装和场景。制作证件照无需选择模板，直接选规格和底色即可。'],
  [Images,'编辑与下载','在「我的作品」中进入编辑。按住照片查看相同裁剪下的原图，或打开左右对比并拖动分界线。保存修改会生成独立版本，下载的是已保存版本。证件照支持六寸排版。']
]
</script>
<template>
  <main class="page help">
    <header class="page-heading"><div><p class="eyebrow">STUDIO GUIDE</p><h1>帮助与隐私</h1></div>
      <RouterLink view-transition class="button primary" to="/studio">前往工作台 <ArrowUpRight :size="18"/></RouterLink>
    </header>
    <section v-for="[icon,title,body] in topics" :key="title">
      <h2><component :is="icon" :size="22"/>{{title}}</h2>
      <p class="muted">{{body}}</p>
    </section>
    <section><h2><CreditCard :size="22"/>订单与反馈</h2><MockNotice>支付为模拟支付，客服反馈接口暂未实现。</MockNotice></section>
  </main>
</template>
<style scoped>
.help { max-width:1120px }
section { display:grid; grid-template-columns:30% 1fr; padding:32px 0; border-top:1px solid var(--line); gap:20px }
h2 { font-size:20px; display:flex; gap:12px; margin:0; align-items:center; align-self:start }
h2 svg { color:var(--accent) }
.muted { margin:0; font-size:15px }
@media(max-width:740px) { section { grid-template-columns:1fr; gap:14px; padding-block:22px } }
</style>
