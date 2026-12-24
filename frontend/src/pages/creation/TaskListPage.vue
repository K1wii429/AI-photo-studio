<script setup>
import {ref,watch,onBeforeUnmount} from 'vue'
import {Sparkles} from 'lucide-vue-next'
import {session,useRemote} from '../../live/api'
import AuthRequired from '../user/AuthRequired.vue'
import ErrorNotice from '../../live/ErrorNotice.vue'
const remote=useRemote(()=>session.loggedIn?'/tasks':null)
const labels={done:'已完成',failed:'失败',cancelled:'已取消',pending:'排队中',running:'处理中'}
const categories={general:'创作',idphoto:'证件照',professional:'职业形象',portrait:'自然写真',avatar:'头像',graduation:'毕业纪念',background:'背景'}
const refreshing=ref(false)
let timer,alive=true
function schedule(){
 clearTimeout(timer)
 if(session.loggedIn&&!remote.error&&(remote.data||[]).some(item=>['pending','running'].includes(item.status))){
  timer=setTimeout(async()=>{if(!alive)return;refreshing.value=true;await remote.reload();refreshing.value=false;if(alive)schedule()},2000)
 }
}
watch([()=>remote.data,()=>remote.error,()=>session.revision],schedule,{immediate:true})
onBeforeUnmount(()=>{alive=false;clearTimeout(timer)})
</script>
<template>
 <AuthRequired v-if="!session.loggedIn" :ready="session.ready" />
 <main v-else class="page"><header class="page-heading"><div><h1>我的创作任务</h1><p class="muted">查看处理状态与生成方案；未完成的任务会自动刷新。</p></div><RouterLink class="button primary" to="/studio">新建创作</RouterLink></header><ErrorNotice :error="remote.error"/>
  <div class="task-list">
   <RouterLink v-for="task in remote.data||[]" :key="task.id" class="panel task" :to="'/tasks/'+task.id"><Sparkles/><div><h3>创作 #{{task.id}}</h3><p class="muted">{{categories[task.params?.category]||'创作'}} · {{task.route==='cloud'?'云端':'本地'}} · {{task.mock?'模拟生成':'真实处理'}}</p><p v-if="task.error" class="task-error">{{task.error}}</p></div><span class="badge">{{labels[task.status]||task.status}} · {{task.progress}}%</span></RouterLink>
   <div v-if="!remote.loading&&remote.data?.length===0" class="empty-state">还没有创作任务。</div>
   <p v-if="remote.loading&&!refreshing" class="notice" role="status">正在读取任务…</p>
   <button class="button secondary" :disabled="remote.loading" @click="remote.reload">{{remote.error?'重新读取任务':'刷新任务列表'}}</button>
  </div>
 </main>
</template>
<style scoped>.task-error{color:#ffd0c5!important;line-height:1.7;max-width:60ch;overflow-wrap:anywhere}.task>div{min-width:0}</style>
