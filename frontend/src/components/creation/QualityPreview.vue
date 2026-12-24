<script setup>
import {computed} from 'vue'
import PrivateImage from '../../live/PrivateImage.vue'
const props=defineProps({src:String,privateImage:Boolean,quality:Object})
const displayedPoints=computed(()=>{const points=props.quality?.landmarks||[];const anchors=points.filter(point=>['left_eye','right_eye','nose','mouth_left','mouth_right','chin','forehead'].includes(point.name));return anchors.length?anchors:points.filter((_,index)=>index%20===0)})
function box(face,quality) {
 const width=quality?.metrics?.width||1,height=quality?.metrics?.height||1
 return {left:`${face.x/width*100}%`,top:`${face.y/height*100}%`,width:`${face.width/width*100}%`,height:`${face.height/height*100}%`}
}
</script>
<template>
 <div class="quality-preview">
  <div class="quality-image">
   <PrivateImage v-if="privateImage" :src="src" alt="当前处理照片预览" />
   <img v-else :src="src" alt="当前处理照片预览" />
   <span v-for="(face,index) in quality?.faces||[]" :key="index" class="face-outline" :style="box(face,quality)" aria-hidden="true" />
   <span v-for="(point,index) in displayedPoints" :key="`point-${index}`" class="eye-point" :style="{left:`${point.x/(quality.metrics?.width||1)*100}%`,top:`${point.y/(quality.metrics?.height||1)*100}%`}" aria-hidden="true" />
  </div>
  <section v-if="quality" class="quality-feedback" :class="quality.passed?'passed':'rejected'" aria-label="照片质检结果" role="status" aria-live="polite">
   <strong>{{quality.passed?'照片质检通过':'照片未通过质检，请重拍或重传'}}</strong>
   <p>检测到 {{quality.face_count}} 张人脸<span v-if="quality.landmarks?.length"> · 已定位 {{quality.landmarks.length}} 个面部关键点</span></p>
   <ul v-if="quality.issues?.length"><li v-for="issue in quality.issues" :key="issue">{{issue}}</li></ul>
   <p v-for="warning in quality.warnings||[]" :key="warning" class="quality-warning">{{warning}}</p>
   <small v-if="quality.metrics">{{quality.metrics.width}} × {{quality.metrics.height}} 像素 · 清晰度 {{quality.metrics.sharpness}} · 亮度 {{quality.metrics.brightness}}</small>
  </section>
 </div>
</template>
<style scoped>
.quality-preview{text-align:center}.quality-image{position:relative;display:inline-block;max-width:100%;line-height:0;background:#0a1019;border-radius:12px;overflow:hidden}.quality-image :deep(img){display:block;width:auto;max-width:100%;height:auto;max-height:390px;object-fit:contain}.face-outline{position:absolute;border:2px solid var(--accent);box-sizing:border-box;pointer-events:none;box-shadow:0 0 12px rgba(200,228,255,.35)}.eye-point{position:absolute;width:7px;height:7px;background:var(--accent-warm);box-shadow:0 0 0 2px #09111d;border-radius:50%;transform:translate(-50%,-50%);pointer-events:none}.quality-feedback{text-align:left;padding:15px;border-radius:12px;margin:16px 0;background:var(--accent-cool-soft);border:1px solid rgba(200,228,255,.22);font-size:13px;line-height:1.8}.quality-feedback.rejected{background:#e87c6a15;border-color:#e87c6a44;color:#ffd0c5}.quality-feedback.passed strong{color:var(--accent)}.quality-feedback p{margin:8px 0}.quality-feedback ul{padding-left:20px}.quality-feedback small,.quality-warning{color:var(--muted)}
</style>
