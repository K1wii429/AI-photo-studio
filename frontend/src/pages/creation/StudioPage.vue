<script setup>
import {ref,computed,watch,onBeforeUnmount,nextTick} from 'vue'
import {useRoute,useRouter} from 'vue-router'
import {Upload,Camera,Sparkles,ArrowRight,SlidersHorizontal,History,Check,LogIn} from 'lucide-vue-next'
import {initialLook,lightPrompt,looks} from '../../lib/looks'
import {request,session,useRemote} from '../../live/api'
import ErrorNotice from '../../live/ErrorNotice.vue'
import MockNotice from '../../live/MockNotice.vue'
import CameraDialog from '../../components/creation/CameraDialog.vue'
import QualityPreview from '../../components/creation/QualityPreview.vue'
import TemplatePicker from '../../components/creation/TemplatePicker.vue'
import QwenExample from '../../components/creation/QwenExample.vue'

const query=useRoute(),router=useRouter()
const templates=useRemote('/templates'),routes=useRemote(()=>session.loggedIn?'/tasks/routes':null)
const categories=[['general','全部'],['idphoto','证件照'],['professional','职业形象'],['portrait','自然写真'],['avatar','头像'],['graduation','毕业纪念'],['children','儿童成长']]
const specs=[['one_inch','一寸 · 25×35mm / 295×413px'],['two_inch','二寸 · 35×49mm / 413×579px'],['small_two_inch','小二寸 · 33×48mm / 390×567px'],['avatar','头像 · 512×512px'],['portrait','肖像 · 600×800px']]
const category=ref(query.query.category||'general'),template=ref(Number(query.query.template)||0)
const engine=ref('cloud'),spec=ref('one_inch'),cropSpec=ref(category.value==='avatar'?'avatar':'portrait'),autoCrop=ref(false),background=ref('white'),count=ref(1),instruction=ref(''),consent=ref(false),guardianConsent=ref(false)
const entryLook=initialLook(query.query)
const selectedLook=ref(entryLook)
const descriptions=ref({})
const localLooks=computed(()=>looks.filter(look=>category.value==='general'||category.value===look.category))
const direction=computed({
 get() {
  const item=selectedLook.value
  if(!item) return ''
  const lighting=item.id===entryLook?.id ? lightPrompt(query.query) : ''
  return descriptions.value[item.id] ?? item.prompt+lighting
 },
 set(value) { descriptions.value[selectedLook.value.id]=value }
})
function chooseLook(look) {
 template.value=0
 if(selectedLook.value?.id===look.id){selectedLook.value=null;return}
 category.value=look.category
 selectedLook.value=look
}
async function applyExample(look) {
 if(selectedLook.value?.id!==look.id)chooseLook(look)
 await nextTick()
 document.getElementById('look-prompt')?.focus()
}
const dragging=ref(false)
function drop(event) {
 dragging.value=false
 if(!locked.value) selectFile(event.dataTransfer.files[0])
}
const file=ref(null),localUrl=ref(''),source=ref(null),sourceQuality=ref(null),cropped=ref(null),quality=ref(null)
const busy=ref(''),checkingFile=ref(false),error=ref(''),message=ref(''),cameraOpen=ref(false),input=ref(null)
const styling=ref({face:'',hair:'',clothes:'',pose:'',expression:''})
const styleControls=[['face','五官细节',['自然提亮眼周，保留眼形','轻微淡化黑眼圈，保留五官比例']],['hair','发型',['自然短发','自然披肩发','低马尾']],['clothes','服装',['深色商务西装','简洁白衬衫','现代新中式立领服装','黑色学士服']],['pose','姿态',['自然正面站姿','轻微侧身肖像','放松坐姿']],['expression','表情',['自然微笑','平静自信']]]
let alive=true,revision=0,controller=null,preferenceUser=null,restoring=false
const locked=computed(()=>!!busy.value||checkingFile.value)
const activePhoto=computed(()=>cropped.value||source.value)
const previewSrc=computed(()=>activePhoto.value?.path||localUrl.value)
const effectiveSpec=computed(()=>category.value==='idphoto'?spec.value:cropSpec.value)
const checkMode=computed(()=>category.value==='idphoto'?'strict':'creative')
const selectedEngine=computed(()=>category.value==='idphoto'?null:routes.data?.routes?.find(item=>item.value===engine.value))
const awaitingCloud=computed(()=>session.loggedIn&&category.value!=='idphoto'&&engine.value==='cloud'&&!selectedEngine.value)
function isTokenDance(item){return item?.value==='cloud'&&item.provider==='tokendance'&&item.mock===false}
function engineLabel(item){
 if(item.value==='cloud')return isTokenDance(item)?'TokenDance 云端':'千问云端'
 return category.value==='idphoto'?'本地证件照 · 真实处理':'本地处理'
}
function abortWork(){revision++;controller?.abort();controller=null;busy.value='';checkingFile.value=false}
function restoreSource(){autoCrop.value=false;cropped.value=null;quality.value=sourceQuality.value;message.value='已恢复原始照片。'}
function clearSelection(){abortWork();if(localUrl.value)URL.revokeObjectURL(localUrl.value);localUrl.value='';file.value=null;source.value=null;sourceQuality.value=null;cropped.value=null;quality.value=null;consent.value=false;error.value='';message.value='';if(input.value)input.value.value=''}
watch(()=>session.revision,()=>{descriptions.value={};instruction.value='';clearSelection();cameraOpen.value=false;consent.value=false;preferenceUser=null})
watch(()=>session.user,user=>{
 if(!user||preferenceUser===user.id)return
 preferenceUser=user.id
 const prefs=user.creation_preferences||{}
 restoring=true
 if(!query.query.category&&!query.query.template&&categories.some(item=>item[0]===prefs.category))category.value=prefs.category
 if(specs.some(item=>item[0]===prefs.spec)){
  spec.value=['one_inch','two_inch','small_two_inch'].includes(prefs.spec)?prefs.spec:'one_inch'
  if(!query.query.category&&!query.query.template)cropSpec.value=prefs.spec
 }
 if(['cloud','local'].includes(prefs.route))engine.value=prefs.route
 restoring=false
},{immediate:true})
watch(()=>routes.data,data=>{if(data&&!session.user?.creation_preferences?.route)engine.value=data.default})
watch(()=>templates.data,data=>{
 // An in-flight request must not override a newer manual choice.
 if(!template.value || template.value!==Number(query.query.template)) return
 const requested=data?.find(item=>item.id===template.value)
 if(requested) chooseTemplate(requested.id)
})
watch(category,value=>{selectedLook.value=null;if(!restoring)template.value=0;cropped.value=null;sourceQuality.value=null;quality.value=null;if(value==='avatar')cropSpec.value='avatar';else if(value!=='idphoto')cropSpec.value='portrait'},{flush:'sync'})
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
 selectedLook.value=null
 restoring=false
}
const loginLink=computed(()=>{
 const current={category: category.value}
 if(template.value) current.template=template.value
 if(selectedLook.value) {
  current.look=selectedLook.value.id
  if(current.look===entryLook?.id && lightPrompt(query.query)) {
   for(const key of ['x','y','power','gel']) current[key]=query.query[key]
  }
 }
 const next=router.resolve({path:'/studio',query:current}).fullPath
 return {path:'/login',query:{next}}
})
defineExpose({loginLink})
function requireLogin(){if(session.loggedIn)return true;router.push(loginLink.value);return false}
function startCamera(){if(requireLogin())cameraOpen.value=true}
function begin(stage){error.value='';message.value='';controller?.abort();controller=new AbortController();busy.value=stage;return{expected:revision,signal:controller.signal}}
function current(context){return alive&&context.expected===revision&&!context.signal.aborted&&session.loggedIn}
async function ensureQuality(context){
 if(!file.value)throw new Error('请先上传或拍摄照片。')
 if(!consent.value)throw new Error('请先确认照片授权和处理方式。')
 if(!source.value){const form=new FormData();form.append('file',file.value);form.append('consent','true');const uploaded=await request('/photos/upload',{method:'POST',body:form,signal:context.signal});if(!current(context))throw new DOMException('会话已变化','AbortError');source.value=uploaded}
 if(!sourceQuality.value){const result=await request('/ai/check',{method:'POST',body:{photo_id:source.value.id,mode:checkMode.value},signal:context.signal});if(!current(context))throw new DOMException('会话已变化','AbortError');sourceQuality.value=result;quality.value=result}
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
 const result=await request('/photos/crop',{method:'POST',body:{photo_id:source.value.id,spec:effectiveSpec.value,mode:checkMode.value},signal:context.signal})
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
 const details=category.value==='idphoto' ? [] : styleControls
  .filter(([key])=>styling.value[key])
  .map(([key,label])=>label+'：'+styling.value[key])
 const params={
  category:category.value,
  guardian_consent:category.value==='children'?guardianConsent.value:false,
  spec:category.value==='idphoto'?spec.value:(autoCrop.value?effectiveSpec.value:null),
  background:background.value, n:count.value,
  instruction:[direction.value,instruction.value,...details].filter(Boolean).join('；').replaceAll('。；','。')
 }
 const route=category.value==='idphoto'?'local':engine.value,templateId=template.value||null
 try{
  if(category.value==='children'&&!guardianConsent.value)throw new Error('儿童成长照需由监护人或获监护人授权者勾选确认后再生成。')
  if(params.instruction.length>2000)throw new Error('创作描述与细节设置合计不能超过 2000 字，请缩短后重试。')
  // 使用风格模板或云端创作时默认保留完整原图构图，给足背景与肩部空间；仅勾选自动预裁剪时先裁切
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
  <header class="page-heading">
    <div><p class="eyebrow">PORTRAIT WORKSPACE</p><h1>创作工作台</h1></div>
    <div class="studio-actions">
      <RouterLink view-transition to="/tools" class="button secondary"><SlidersHorizontal :size="16"/>精修与换底</RouterLink>
      <RouterLink view-transition to="/tasks" class="button secondary"><History :size="16"/>创作任务</RouterLink>
    </div>
  </header>
  <div class="creation-layout">
   <section class="panel upload-panel">
    <div class="creation-title"><span>01</span><h3>原始照片</h3></div>
    <QualityPreview v-if="previewSrc" :src="previewSrc" :private-image="!!activePhoto" :quality="quality" />
    <button v-else class="upload-zone" :class="{dragging}" :disabled="locked" @click="input.click()"
      @dragover.prevent="dragging=true" @dragleave="dragging=false" @drop.prevent="drop">
      <span class="upload-icon"><Upload :size="25"/></span>
      <strong>{{dragging?'松开以导入照片':checkingFile?'正在检查文件…':'点击上传照片'}}</strong>
      <span>可拖入 JPG、PNG 或 WebP，最大 10 MB</span>
    </button>
    <input ref="input" type="file" hidden accept="image/jpeg,image/png,image/webp" aria-label="上传照片文件" :disabled="!!busy" @change="selectFile($event.target.files[0])" />
    <p v-if="file" class="muted selected-file">{{file.name}}</p>
    <div class="row-actions upload-buttons"><button v-if="previewSrc" class="button secondary" :disabled="locked" @click="input.click()">重新上传</button><button class="button secondary" :disabled="locked" @click="startCamera"><Camera :size="16"/>打开摄像头 / 重拍</button><button v-if="previewSrc" class="button secondary" :disabled="locked" @click="clearSelection">清除照片</button></div>
    <p v-if="!session.loggedIn" class="notice sign-in">
      <RouterLink view-transition :to="loginLink"><LogIn :size="15"/>登录后拍照、质检和生成</RouterLink>
      当前可在本机预览。登录后需重新选取照片。
    </p>
    <details class="shoot-guide"><summary>怎样选照片更合适？</summary><p>面向镜头，露出完整五官。选择光线均匀、睁眼的清晰单人照，避免逆光。</p></details>
    <label class="check-line"><input v-model="consent" type="checkbox" :disabled="locked||!!source"/>确认照片为本人或已获授权，同意本机处理；选择云端生成时允许将照片发送至模型服务。</label>
    <button class="button secondary quality-check-button" :disabled="locked||!file||!consent" @click="checkPhoto">{{busy==='check'?'正在检测…':'上传并检查照片'}}</button>
    <div v-if="sourceQuality?.passed" class="crop-controls">
     <h4>构图与输出规格</h4><label class="field">输出规格<select v-if="category!=='idphoto'" v-model="cropSpec" :disabled="locked"><option v-for="[value,label] in specs" :key="value" :value="value">{{label}}</option></select><span v-else class="muted">{{specs.find(item=>item[0]===spec)?.[1]}}</span></label>
     <label class="check-line"><input v-model="autoCrop" type="checkbox" :disabled="locked"/>生成前按所选规格预裁剪（默认关闭，保留完整头肩与环境空间供换景换装）</label>
     <div class="row-actions"><button class="button secondary" :disabled="locked" @click="cropPhoto">{{busy==='crop'?'正在裁剪…':'预览自动裁剪'}}</button><button class="button secondary" :disabled="locked||!cropped" @click="restoreSource">恢复原图</button></div>
     <p v-if="cropped" class="muted">当前使用裁剪副本：{{cropped.width}} × {{cropped.height}} 像素；原图已保留。</p>
    </div>
    <ErrorNotice :error="error"/><p v-if="message" class="notice" role="status">{{message}}</p>
   </section>
   <section class="configuration">
    <div class="panel">
     <div class="creation-title"><span>02</span><h3>摄影风格</h3></div>
     <div class="segmented"><button v-for="[code,label] in categories" :key="code" :disabled="locked" :class="{active:category===code}" :aria-pressed="category===code" @click="category=code;template=0;selectedLook=null">{{label}}</button></div>
     <template v-if="localLooks.length">
       <div class="preset-choices">
         <button v-for="look in localLooks" :key="look.id" :aria-pressed="selectedLook?.id===look.id"
           :disabled="locked" @click="chooseLook(look)">
           <img :src="look.image" :style="{objectPosition:look.position+' 25%'}" alt="">
           <span>{{look.name}}</span><Check v-if="selectedLook?.id===look.id" :size="20"/>
         </button>
       </div>
       <div v-if="selectedLook" class="field chosen-look">
         <span><label for="look-prompt">{{selectedLook.name}} · 风格描述</label> <button type="button" :disabled="locked" @click.prevent="selectedLook=null">移除预设</button></span>
         <textarea id="look-prompt" v-model="direction" aria-label="风格描述" :disabled="locked" maxlength="2000"/>
       </div>
       <p v-else class="style-selection-note">点选样片可填入风格描述，也可以直接写下你的想法。</p>
     </template>
     <TemplatePicker v-if="templates.loading||templates.error||templates.data?.length||template"
       :model-value="template" @update:modelValue="chooseTemplate" :templates="templates.data||[]" :category="category"
       :loading="templates.loading" :error="templates.error" :disabled="locked" @retry="templates.reload" />
     <div v-if="category==='idphoto'" class="form-grid spec-row"><label class="field">尺寸规格<select v-model="spec" :disabled="locked"><option v-for="[value,label] in specs.filter(item=>['one_inch','two_inch','small_two_inch'].includes(item[0]))" :key="value" :value="value">{{label}}</option></select></label><label class="field">背景颜色<select v-model="background" :disabled="locked"><option value="white">白色</option><option value="blue">蓝色</option><option value="red">红色</option></select></label></div>
     <label v-if="category==='children'" class="check-line"><input v-model="guardianConsent" type="checkbox" :disabled="locked"/>确认已获儿童监护人授权，仅生成适龄自然成长纪念照。</label>
     <label class="field">{{selectedLook?'补充要求':'创作描述'}}<textarea v-model="instruction" :disabled="locked" maxlength="2000" placeholder="自然的表情、柔和侧光，保留真实五官和年龄特征" /></label>
     <details v-if="category!=='idphoto'"><summary class="advanced-toggle">细节设置 · 五官 / 发型 / 服装 / 姿态 / 表情</summary><div class="form-grid"><label v-for="[key,label,options] in styleControls" :key="key" class="field">{{label}}<select v-model="styling[key]" :disabled="locked"><option value="">保持原样</option><option v-for="value in options" :key="value" :value="value">{{value}}</option></select></label></div></details>
    </div>
    <div class="panel engine-panel">
     <div class="creation-title"><span>03</span><h3>生成设置</h3>
      <QwenExample v-if="category!=='idphoto'" :initially-open="query.query.example==='qwen'" :disabled="locked" @apply="applyExample"/>
     </div>
     <div class="form-grid">
      <label class="field">处理引擎
       <select :value="category==='idphoto'?'local':engine" :disabled="locked||category==='idphoto'" @change="engine=$event.target.value">
        <option v-for="item in routes.data?.routes||[{value:'cloud'},{value:'local'}]" :key="item.value" :value="item.value">
         {{engineLabel(item)}}{{item.mock&&category!=='idphoto'?' · Mock':''}}
        </option>
       </select>
      </label>
      <label class="field">方案数量<select v-model.number="count" :disabled="locked"><option v-for="n in [1,2,3,4]" :key="n" :value="n">{{n}} 个方案</option></select></label>
     </div>
     <MockNotice v-if="selectedEngine?.mock">当前路线尚未配置真实生成引擎</MockNotice>
     <p v-else-if="isTokenDance(selectedEngine)" id="cloud-notice" class="notice cloud-notice" role="status">
      <strong>模型 · {{selectedEngine.model}}</strong>
      照片将发送至 TokenDance。<span>预计生成 {{count}} 张，可能按张计费。</span>
     </p>
     <ErrorNotice :error="routes.error"/><ErrorNotice :error="error"/>
     <button v-if="routes.error" class="button secondary" :disabled="routes.loading" @click="routes.reload">重新读取引擎</button>
     <button class="button primary generate-button" :aria-describedby="isTokenDance(selectedEngine)?'cloud-notice':null" :disabled="locked||awaitingCloud||(template>0&&templates.loading)||!file||!consent" @click="generate"><Sparkles :size="17"/>{{busy==='generate'?'质检、构图与任务提交中…':'生成我的照片'}}<ArrowRight :size="17"/></button>
    </div>
   </section>
  </div>
  <CameraDialog v-if="cameraOpen&&session.loggedIn" @close="cameraOpen=false" @capture="selectFile" />
 </main>
</template>
<style scoped>
.selected-file{font-size:12px;overflow-wrap:anywhere}.upload-buttons{flex-wrap:wrap;justify-content:flex-start}.quality-check-button{margin-top:18px;width:100%}.crop-controls{margin-top:24px;border-top:1px solid #ffffff25;padding-top:20px}.crop-controls h4{margin-bottom:18px}.crop-controls p{font-size:12px;line-height:1.8}.crop-controls .row-actions{flex-wrap:wrap}.shoot-guide{margin:20px 0}

.page-heading h1 { margin:0 }
.creation-layout { grid-template-columns:minmax(300px,.85fr) minmax(0,1.85fr); gap:24px }
.upload-panel,.configuration { min-width:0 }
.creation-title { gap:12px; margin-bottom:22px }
.creation-title>span { color:var(--accent); font-size:14px; letter-spacing:.04em }
.creation-title h3 { font-size:20px; font-weight:550 }
.upload-zone { height:clamp(205px,30vh,340px); border:1px dashed #cde4ff61; border-radius:18px; gap:12px; background:#a7cfff09; transition:background .3s,border-color .3s }
.upload-zone>* { pointer-events:none }
.upload-zone strong { font-weight:500; font-size:17px }
.upload-zone>span { font-size:13px; color:#c4cfde; line-height:1.6 }
.upload-zone .upload-icon { width:60px; height:60px; margin-bottom:5px; display:grid; place-items:center; border-radius:50%; border:1px solid var(--line); background:linear-gradient(145deg,#e7f5ff20,#fff1); transition:transform .4s var(--spring) }
.upload-zone svg { color:#d4edff }
.upload-zone:is(:hover,.dragging) { border-color:var(--accent); background:#95cdfd14 }
.upload-zone:is(:hover,.dragging) .upload-icon { transform:translateY(-5px) scale(1.08) }
.upload-buttons { margin:14px 0 }
.upload-buttons .button { font-size:14px; flex:auto }
.sign-in { color:var(--muted); font-size:13px }
.sign-in a { display:flex; align-items:center; gap:8px; color:#d3ebff; font-size:14px; font-weight:600; margin-bottom:4px }
summary { cursor:pointer; font-size:14px }
.preset-choices { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:14px; margin:22px 0 }
.preset-choices button { position:relative; overflow:hidden; border-radius:15px; border:1px solid #ffffff2b; padding:0; animation:rise .4s var(--ease); background:#0e1824 }
.preset-choices button[aria-pressed=true] { outline:2px solid var(--accent); outline-offset:2px }
.preset-choices button:focus-visible { outline-color:white; box-shadow:0 0 0 6px #228dfa }
.preset-choices img { aspect-ratio: .93; width:100%; transition:transform .5s var(--ease) }
.preset-choices button:hover img { transform:scale(1.06) }
.preset-choices span { position:absolute; inset:auto 0 0; background:linear-gradient(transparent,#050a13e0); text-align:left; font-size:14px; padding:32px 12px 12px }
.preset-choices svg { position:absolute; right:10px; top:10px; border-radius:50%; padding:3px; color:#0d1f32; background:var(--accent); animation:rise .3s var(--spring) }
.chosen-look { animation:rise .3s var(--ease) }
.chosen-look button { color:var(--accent); font-size:13px; padding:0 2px }
.field textarea { line-height:1.7; min-height:86px }
.spec-row { margin-top:22px }
.cloud-notice strong { display:block; color:var(--accent); font-weight:550; overflow-wrap:anywhere }
.cloud-notice span { display:inline-block }
@media(max-width:1100px) { .preset-choices { grid-template-columns:repeat(3,minmax(0,1fr)) } }
@media(max-width:870px) {
 .creation-layout { grid-template-columns:minmax(0,1fr) }
 .preset-choices { grid-template-columns:repeat(4,minmax(0,1fr)) }
 .studio-actions { gap:8px }
}
@media(max-width:580px) {
 .preset-choices { grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px }
 .studio-actions .button { padding-inline:11px }
 .panel { padding:18px }
 .check-line { font-size:13px }
}
</style>
