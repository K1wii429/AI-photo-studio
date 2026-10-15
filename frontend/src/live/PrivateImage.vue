<script setup>
import {ref,watch,onBeforeUnmount} from 'vue'
import {session} from './api'
const props=defineProps({src:String,alt:{type:String,default:''}})
const url=ref(''),error=ref('');let controller,owned=''
function clear(){controller?.abort();if(owned)URL.revokeObjectURL(owned);owned='';url.value=''}
watch(()=>[props.src,session.revision],async()=>{clear();error.value='';if(!props.src)return;if(!props.src.startsWith('/files/')){url.value=props.src;return}controller=new AbortController();const active=controller;try{const token=localStorage.getItem('token'),response=await fetch(props.src,{headers:token?{Authorization:'Bearer '+token}:{},signal:active.signal});if(!response.ok)throw new Error('图片无法读取');const blob=await response.blob();if(!active.signal.aborted){owned=URL.createObjectURL(blob);url.value=owned}}catch(e){if(!active.signal.aborted)error.value=e.message}},{immediate:true})
onBeforeUnmount(clear)
</script>
<template><img v-if="url" :src="url" :alt="alt"><span v-else class="image-placeholder" role="status">{{error||'正在加载…'}}</span></template>
