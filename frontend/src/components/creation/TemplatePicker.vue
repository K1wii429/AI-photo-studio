<script setup>
import {ref,computed} from 'vue'
import {selectStyles} from '../../lib/styleCatalog'
import PrivateImage from '../../live/PrivateImage.vue'
import Dialog from '../../pages/user/Dialog.vue'
import ErrorNotice from '../../live/ErrorNotice.vue'
const props=defineProps({templates:{type:Array,default:()=>[]},category:String,modelValue:Number,loading:Boolean,error:String,disabled:Boolean})
const emit=defineEmits(['update:modelValue','retry'])
const search=ref(''),expanded=ref(false),preview=ref(null)
const visible=computed(()=>{
 const items=selectStyles(props.templates,props.category,expanded.value,search.value)
 const selected=props.templates.find(item=>item.id===props.modelValue)
 if(selected&&!items.some(item=>item.id===selected.id)&&(!props.category||props.category==='general'||selected.category===props.category)&&(!search.value||selected.name.includes(search.value)))return[selected,...items]
 return items
})
const scoped=computed(()=>props.templates.filter(t=>props.category==='general'||!props.category||t.category===props.category))
</script>
<template>
 <div>
  <label class="field template-search">筛选参考模板<input v-model="search" :disabled="disabled" maxlength="100" placeholder="按模板名称搜索" /></label>
  <ErrorNotice :error="error" /><button v-if="error" class="button secondary" :disabled="disabled" @click="emit('retry')">重新加载模板</button>
  <p v-if="loading" class="notice" role="status">正在读取模板…</p>
  <div v-else-if="!error && !visible.length" class="notice template-empty">{{search?'没有匹配的模板，请调整搜索条件。':'此分类暂无上架模板，可使用原图和创作描述继续，或由管理员添加模板。'}}</div>
  <div class="template-options">
   <article v-for="item in visible" :key="item.id" class="template-choice" :class="{selected:modelValue===item.id}">
    <button class="template-option" :disabled="disabled" :aria-pressed="modelValue===item.id" :aria-label="`选择模板 ${item.name}`" @click="emit('update:modelValue',item.id)">
     <PrivateImage v-if="item.image_path" :src="item.image_path" :alt="item.name" /><span v-else class="template-placeholder">暂无图片</span>
     <span>{{item.name}}</span><span v-if="modelValue===item.id" class="template-check">已选择</span>
    </button>
    <button class="button secondary template-preview" :disabled="disabled" :aria-label="`预览模板 ${item.name}`" @click="preview=item">预览大图</button>
   </article>
  </div>
  <div class="row-actions"><button v-if="!search && (scoped.length>visible.length||expanded)" class="button secondary" :disabled="disabled" @click="expanded=!expanded">{{expanded?'收起历史参考素材':'查看更多参考素材'}}</button><button class="button secondary" :disabled="disabled||!modelValue" @click="emit('update:modelValue',0)">不使用模板</button></div>
  <Dialog v-if="preview" :title="preview.name" @close="preview=null"><PrivateImage v-if="preview.image_path" :src="preview.image_path" :alt="preview.name" class="template-large-image" /><p v-else class="notice">该模板暂无预览图片。</p><p class="muted">参考图用于服装、环境和构图，请以最终生成结果为准。</p><button class="button primary" :disabled="disabled" @click="emit('update:modelValue',preview.id);preview=null">使用这个模板</button></Dialog>
 </div>
</template>
<style scoped>
.template-search{margin-top:18px}.template-choice{min-width:0;padding:5px;border:1px solid var(--line);border-radius:14px;transition:border-color 180ms var(--ease),background-color 180ms var(--ease)}.template-choice.selected{border-color:var(--accent-warm);background:var(--accent-warm-soft)}.template-choice .template-option{width:100%;border:none;background:transparent}.template-choice .template-option :deep(img){height:150px;width:100%;object-fit:cover}.template-choice .template-preview{width:100%;padding:9px 3px;font-size:12px;min-height:36px}.template-placeholder{display:flex!important;align-items:center;justify-content:center;min-height:150px;background:#ffffff08}.template-check{color:var(--accent-warm);font-size:12px!important;min-height:0!important;padding-top:0!important}.template-large-image{width:100%;height:auto;max-height:65vh;object-fit:contain}.template-empty{font-size:13px;line-height:1.8}
</style>
