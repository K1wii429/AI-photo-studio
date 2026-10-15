<script setup>
import {ref,computed,watch,onBeforeUnmount} from 'vue'
import {useRoute,useRouter} from 'vue-router'
import {Upload,Camera,Sparkles,ArrowRight} from 'lucide-vue-next'
import {request,session,useRemote} from '../../live/api'
import ErrorNotice from '../../live/ErrorNotice.vue'
import MockNotice from '../../live/MockNotice.vue'
import CameraDialog from '../../components/creation/CameraDialog.vue'
import QualityPreview from '../../components/creation/QualityPreview.vue'
import TemplatePicker from '../../components/creation/TemplatePicker.vue'

const query=useRoute(),router=useRouter()
const templates=useRemote('/templates'),routes=useRemote(()=>session.loggedIn?'/tasks/routes':null)
const categories=[['general','全部'],['idphoto','证件照'],['professional','职业形象'],['portrait','自然写真'],['avatar','头像'],['graduation','毕业纪念']]
const specs=[['one_inch','一寸 · 25×35mm / 295×413px'],['two_inch','二寸 · 35×49mm / 413×579px'],['small_two_inch','小二寸 · 33×48mm / 390×567px'],['avatar','头像 · 512×512px'],['portrait','肖像 · 600×800px']]
const category=ref(query.query.category||'general'),template=ref(Number(query.query.template)||0)
const engine=ref('cloud'),spec=ref('one_inch'),cropSpec=ref('portrait'),autoCrop=ref(true),background=ref('white'),count=ref(1),instruction=ref(''),consent=ref(false)
const file=ref(null),localUrl=ref(''),source=ref(null),sourceQuality=ref(null),cropped=ref(null),quality=ref(null)
const busy=ref(''),checkingFile=ref(false),error=ref(''),message=ref(''),cameraOpen=ref(false),input=ref(null)
const styling=ref({face:'',hair:'',clothes:'',pose:'',expression:''})
const styleControls=[['face','五官细节',['自然提亮眼周，保留眼形','轻微淡化黑眼圈，保留五官比例']],['hair','发型',['自然短发','自然披肩发','低马尾']],['clothes','服装',['深色商务西装','简洁白衬衫','现代新中式立领服装','黑色学士服']],['pose','姿态',['自然正面站姿','轻微侧身肖像','放松坐姿']],['expression','表情',['自然微笑','平静自信']]]
let alive=true,revision=0,controller=null,preferenceUser=null,restoring=false
const locked=computed(()=>!!busy.value||checkingFile.value)
const activePhoto=computed(()=>cropped.value||source.value)
const previewSrc=computed(()=>activePhoto.value?.path||localUrl.value)
const effectiveSpec=computed(()=>category.value==='idphoto'?spec.value:cropSpec.value)
const engineMock=computed(()=>category.value!=='idphoto'&&routes.data?.routes?.find(item=>item.value===engine.value)?.mock)
function abortWork(){revision++;controller?.abort();controller=null;busy.value='';checkingFile.value=false}
function restoreSource(){autoCrop.value=false;cropped.value=null;quality.value=sourceQuality.value;message.value='已恢复原始照片。'}
function clearSelection(){abortWork();if(localUrl.value)URL.revokeObjectURL(localUrl.value);localUrl.value='';file.value=null;source.value=null;sourceQuality.value=null;cropped.value=null;quality.value=null;consent.value=false;error.value='';message.value='';if(input.value)input.value.value=''}
watch(()=>session.revision,()=>{clearSelection();cameraOpen.value=false;consent.value=false;preferenceUser=null})
watch(()=>session.user,user=>{
 if(!user||preferenceUser===user.id)return
 preferenceUser=user.id
 const prefs=user.creation_preferences||{}
 restoring=true
 if(!query.query.category&&!query.query.template&&categories.some(item=>item[0]===prefs.category))category.value=prefs.category
 if(specs.some(item=>item[0]===prefs.spec)){spec.value=['one_inch','two_inch','small_two_inch'].includes(prefs.spec)?prefs.spec:'one_inch';cropSpec.value=prefs.spec}
 if(['cloud','local'].includes(prefs.route))engine.value=prefs.route
 restoring=false
},{immediate:true})
watch(()=>routes.data,data=>{if(data&&!session.user?.creation_preferences?.route)engine.value=data.default})
watch(()=>templates.data,data=>{const requested=data?.find(item=>item.id===Number(query.query.template));if(requested){restoring=true;category.value=requested.category;template.value=requested.id;restoring=false}})
watch(category,value=>{if(!restoring)template.value=0;cropped.value=null;quality.value=sourceQuality.value;if(value==='avatar')cropSpec.value='avatar';else if(value!=='idphoto')cropSpec.value='portrait'},{flush:'sync'})
watch(effectiveSpec,()=>{const hadCrop=!!cropped.value;cropped.value=null;quality.value=sourceQuality.value;if(hadCrop)message.value='输出规格已更新，请重新预览裁剪。'})
watch(autoCrop,value=>{if(!value)restoreSource()})
async function selectFile(value){
 if(!value||busy.value)return
 clearSelection()
 const expected=revision;checkingFile.value=true
 try{
  if(!['image/jpeg','image/png','image/webp'].includes(value.type)||value.size>10485760||!value.size)throw new Error('请选择 10MB 以内、内容完整的 JPG、PNG 或 WebP 图片。')
  const bitmap=await createImageBitmap(value)
  const valid=bitmap.width>=128&&bitmap.height>=128&&bitmap.width*bitmap.height<=24000000&&Math.max(bitmap.width,bitmap.height)<=10000
  bitmap.close()
  if(!valid)throw new Error('图片边长至少 128 像素，最多 10000 像素且不超过 2400 万像素。')
  if(alive&&expected===revision){file.value=value;localUrl.value=URL.createObjectURL(value)}
 }catch(cause){if(alive&&expected===revision)error.value=cause.message&&/[\u4e00-\u9fff]/.test(cause.message)?cause.message:'照片无法读取，请重新选择完整的 JPG、PNG 或 WebP 图片。'}
 finally{if(alive&&expected===revision)checkingFile.value=false;if(input.value)input.value.value=''}
}
function chooseTemplate(id){
 if(!id){template.value=0;return}
 const selected=templates.data?.find(item=>item.id===id)
 if(!selected){error.value='模板尚未加载或已下架，请刷新后重新选择。';return}
 restoring=true
 category.value=selected.category
 template.value=id
 restoring=false
}
function requireLogin(){if(session.loggedIn)return true;router.push({path:'/login',query:{next:query.fullPath}});return false}
function startCamera(){if(requireLogin())cameraOpen.value=true}
function begin(stage){error.value='';message.value='';controller?.abort();controller=new AbortController();busy.value=stage;return{expected:revision,signal:controller.signal}}
function current(context){return alive&&context.expected===revision&&!context.signal.aborted&&session.loggedIn}
async function ensureQuality(context){
 if(!file.value)throw new Error('请先上传或拍摄照片。')
 if(!consent.value)throw new Error('请先确认照片授权和处理方式。')
 if(!source.value){const form=new FormData();form.append('file',file.value);form.append('consent','true');const uploaded=await request('/photos/upload',{method:'POST',body:form,signal:context.signal});if(!current(context))throw new DOMException('会话已变化','AbortError');source.value=uploaded}
 if(!sourceQuality.value){const result=await request('/ai/check',{method:'POST',body:{photo_id:source.value.id},signal:context.signal});if(!current(context))throw new DOMException('会话已变化','AbortError');sourceQuality.value=result;quality.value=result}
 if(!sourceQuality.value.passed)throw new Error('照片未通过质检，请根据提示重新拍摄或上传。')
 return source.value
}
async function checkPhoto(){
 if(!requireLogin())return
 const context=begin('check')
 try{await ensureQuality(context);if(current(context))message.value='质检通过，可选择输出规格并自动构图。'}catch(cause){if(current(context)&&cause.name!=='AbortError')error.value=cause.message}
 finally{if(context.expected===revision)busy.value=''}
}
async function ensureCrop(context){
 await ensureQuality(context)
 if(cropped.value){if(!cropped.value.quality?.passed)throw new Error('当前裁剪未通过质检，请恢复原图或调整规格。');return cropped.value}
 const result=await request('/photos/crop',{method:'POST',body:{photo_id:source.value.id,spec:effectiveSpec.value},signal:context.signal})
 if(!current(context))throw new DOMException('会话已变化','AbortError')
 cropped.value=result;quality.value=result.quality
 if(!result.quality?.passed)throw new Error('裁剪后的照片未通过质检，请恢复原图或调整规格。')
 return result
}
async function cropPhoto(){
 if(!requireLogin())return
 const context=begin('crop')
 try{const result=await ensureCrop(context);if(current(context)){autoCrop.value=true;message.value=`自动构图完成：${result.width} × ${result.height} 像素。`}}
 catch(cause){if(current(context)&&cause.name!=='AbortError')error.value=cause.message}
 finally{if(context.expected===revision)busy.value=''}
}
async function generate(){
 if(locked.value||!requireLogin())return
 if(template.value&&!templates.data?.some(item=>item.id===template.value)){error.value='模板尚未加载或已下架，请重新选择。';return}
 const context=begin('generate')
 const params={category:category.value,spec:category.value==='idphoto'?spec.value:(autoCrop.value?effectiveSpec.value:null),background:background.value,n:count.value,instruction:[instruction.value,...(category.value==='idphoto'?[]:Object.entries(styling.value).filter(([,value])=>value).map(([key,value])=>styleControls.find(item=>item[0]===key)[1]+'：'+value))].filter(Boolean).join('；')}
 const route=category.value==='idphoto'?'local':engine.value,templateId=template.value||null
 try{
  if(params.instruction.length>2000)throw new Error('创作描述与细节设置合计不能超过 2000 字，请缩短后重试。')
  const photo=autoCrop.value?await ensureCrop(context):await ensureQuality(context)
  const task=await request('/tasks',{method:'POST',body:{photo_id:photo.id,route,template_id:templateId,params},signal:context.signal})
  if(current(context))router.push('/tasks/'+task.id)
 }catch(cause){if(current(context)&&cause.name!=='AbortError')error.value=cause.message}
 finally{if(context.expected===revision)busy.value=''}
}
onBeforeUnmount(()=>{alive=false;clearSelection()})
</script>
<template>
 <main class="page creation-page">
  <header class="page-heading"><div><p class="eyebrow">YOUR CREATIVE SPACE</p><h1>让下一张，更像你。</h1><p class="muted">从一张照片开始，探索你的表达。</p></div><div class="studio-actions"><RouterLink to="/tools" class="button secondary">照片精修与换底</RouterLink><RouterLink to="/tasks" class="button secondary">创作任务</RouterLink></div></header>
  <p v-if="!session.loggedIn" class="notice">可先浏览创作选项；<RouterLink :to="{path:'/login',query:{next:query.fullPath}}">登录后上传质检、拍照和生成</RouterLink>。</p>
  <div class="creation-layout">
   <section class="panel upload-panel">
    <div class="creation-title"><span>01</span><h3>你的原始照片</h3></div>
    <QualityPreview v-if="previewSrc" :src="previewSrc" :private-image="!!activePhoto" :quality="quality" />
    <button v-else class="upload-zone" :disabled="locked" @click="input.click()"><Upload :size="32"/><strong>点击上传照片</strong><span>JPG / PNG / WebP · 最大 10MB</span></button>
    <input ref="input" type="file" hidden accept="image/jpeg,image/png,image/webp" aria-label="上传照片文件" :disabled="!!busy" @change="selectFile($event.target.files[0])" />
    <p v-if="file" class="muted selected-file">{{file.name}}</p>
    <div class="row-actions upload-buttons"><button v-if="previewSrc" class="button secondary" :disabled="locked" @click="input.click()">重新上传</button><button class="button secondary" :disabled="locked" @click="startCamera"><Camera :size="16"/>打开摄像头 / 重拍</button><button v-if="previewSrc" class="button secondary" :disabled="locked" @click="clearSelection">清除照片</button></div>
    <div class="shoot-guide"><h4>拍摄小提示</h4><p>面向镜头，露出完整五官。<br/>选择均匀光线，避免逆光。<br/>使用单人清晰照片，保持睁眼。</p></div>
    <label class="check-line"><input v-model="consent" type="checkbox" :disabled="locked||!!source"/>确认照片为本人或已获授权，同意本机处理；选择云端生成时允许将照片发送至模型服务。</label>
    <button class="button secondary quality-check-button" :disabled="locked||!file||!consent" @click="checkPhoto">{{busy==='check'?'正在检测…':'上传并检查照片'}}</button>
    <div v-if="sourceQuality?.passed" class="crop-controls">
     <h4>构图与输出规格</h4><label class="field">输出规格<select v-if="category!=='idphoto'" v-model="cropSpec" :disabled="locked"><option v-for="[value,label] in specs" :key="value" :value="value">{{label}}</option></select><span v-else class="muted">{{specs.find(item=>item[0]===spec)?.[1]}}</span></label>
     <label class="check-line"><input v-model="autoCrop" type="checkbox" :disabled="locked"/>生成前按所选规格自动构图</label>
     <div class="row-actions"><button class="button secondary" :disabled="locked" @click="cropPhoto">{{busy==='crop'?'正在裁剪…':'预览自动裁剪'}}</button><button class="button secondary" :disabled="locked||!cropped" @click="restoreSource">恢复原图</button></div>
     <p v-if="cropped" class="muted">当前使用裁剪副本：{{cropped.width}} × {{cropped.height}} 像素；原图已保留。</p>
    </div>
    <ErrorNotice :error="error"/><p v-if="message" class="notice" role="status">{{message}}</p>
   </section>
   <section class="configuration">
    <div class="panel">
     <div class="creation-title"><span>02</span><h3>找到适合你的风格</h3></div>
     <div class="segmented"><button v-for="[code,label] in categories" :key="code" :disabled="locked" :class="{active:category===code}" :aria-pressed="category===code" @click="category=code;template=0">{{label}}</button></div>
     <p class="style-selection-note">先选用途，再选风格。参考图用于服装和环境，生成时保留你的五官。</p>
     <TemplatePicker :model-value="template" @update:modelValue="chooseTemplate" :templates="templates.data||[]" :category="category" :loading="templates.loading" :error="templates.error" :disabled="locked" @retry="templates.reload" />
     <div v-if="category==='idphoto'" class="form-grid"><label class="field">尺寸规格<select v-model="spec" :disabled="locked"><option v-for="[value,label] in specs.filter(item=>['one_inch','two_inch','small_two_inch'].includes(item[0]))" :key="value" :value="value">{{label}}</option></select></label><label class="field">背景颜色<select v-model="background" :disabled="locked"><option value="white">白色</option><option value="blue">蓝色</option><option value="red">红色</option></select></label></div>
     <label class="field">创作描述<textarea v-model="instruction" :disabled="locked" maxlength="2000" placeholder="自然的表情、柔和侧光，保留真实五官和年龄特征" /></label>
     <details v-if="category!=='idphoto'"><summary class="advanced-toggle">细节设置 · 五官 / 发型 / 服装 / 姿态 / 表情</summary><div class="form-grid"><label v-for="[key,label,options] in styleControls" :key="key" class="field">{{label}}<select v-model="styling[key]" :disabled="locked"><option value="">保持原样</option><option v-for="value in options" :key="value" :value="value">{{value}}</option></select></label></div></details>
    </div>
    <div class="panel engine-panel">
     <div class="creation-title"><span>03</span><h3>把想法，变成作品。</h3></div>
     <div class="form-grid"><label class="field">处理引擎<select :value="category==='idphoto'?'local':engine" :disabled="locked||category==='idphoto'" @change="engine=$event.target.value"><option v-for="item in routes.data?.routes||[{value:'cloud'},{value:'local'}]" :key="item.value" :value="item.value">{{item.value==='cloud'?'千问云端':category==='idphoto'?'本地证件照 · 真实处理':'本地处理'}}{{item.mock&&category!=='idphoto'?' · Mock':''}}</option></select></label><label class="field">方案数量<select v-model.number="count" :disabled="locked"><option v-for="n in [1,2,3,4]" :key="n" :value="n">{{n}} 个方案</option></select></label></div>
     <MockNotice v-if="engineMock">当前路线尚未配置真实生成引擎</MockNotice><ErrorNotice :error="routes.error"/><ErrorNotice :error="error"/>
     <button class="button primary generate-button" :disabled="locked||(template>0&&templates.loading)||!file||!consent" @click="generate"><Sparkles :size="17"/>{{busy==='generate'?'质检、构图与任务提交中…':'生成我的照片'}}<ArrowRight :size="17"/></button>
    </div>
   </section>
  </div>
  <CameraDialog v-if="cameraOpen&&session.loggedIn" @close="cameraOpen=false" @capture="selectFile" />
 </main>
</template>
<style scoped>
.selected-file{font-size:12px;overflow-wrap:anywhere}.upload-buttons{flex-wrap:wrap;justify-content:flex-start}.quality-check-button{margin-top:18px;width:100%}.crop-controls{margin-top:24px;border-top:1px solid #ffffff25;padding-top:20px}.crop-controls h4{margin-bottom:18px}.crop-controls p{font-size:12px;line-height:1.8}.crop-controls .row-actions{flex-wrap:wrap}.shoot-guide{margin:20px 0}.notice a{color:#d7f57a}
</style>
