<script setup lang="ts">
import {ref,watch} from 'vue';
import {api} from './api';
import {displayDate} from './workflow';
import PrivatePhoto from './PrivatePhoto.vue';
const props=defineProps<{dogId:number,screeningId?:number}>();
const previous=ref<any>(),loading=ref(false),error=ref('');
const angles=[{view:'front',name:'正面',instruction:'镜头与门齿平齐，轻抬唇缘，拍到前牙及牙龈边缘。'},{view:'left',name:'犬只左侧',instruction:'从犬只自身左侧拍摄，轻抬侧面唇缘，尽量拍到外侧后牙与牙龈交界。'},{view:'right',name:'犬只右侧',instruction:'换到犬只自身右侧，以相似距离和光线记录另一侧。'}];
let request=0;
async function load(){const current=++request;previous.value=undefined;error.value='';if(!props.dogId)return;loading.value=true;try{const {data}=await api.get(`/dogs/${props.dogId}/timeline`);if(current!==request)return;previous.value=[...data].filter((r:any)=>r.status==='completed'&&r.id!==props.screeningId).sort((a:any,b:any)=>String(b.created_at).localeCompare(String(a.created_at)))[0]}catch{if(current===request)error.value='上次照片暂时未能加载，不影响本次上传。'}finally{if(current===request)loading.value=false}}
watch(()=>[props.dogId,props.screeningId],load,{immediate:true});
function previousId(view:string){return previous.value?.photos?.find((p:any)=>p.view===view)?.id}
</script>

<template>
  <section class="photo-guide workflow-section" aria-labelledby="photo-guide-heading">
    <h2 id="photo-guide-heading">先准备好光线和角度</h2>
    <div class="photo-basics"><p><strong>光线</strong>靠近明亮窗边，避免背光和强闪光；擦净镜头，画面清晰后再拍。</p><p><strong>姿势</strong>让犬只保持舒服姿势，轻抬唇缘即可；不强行张嘴、不放入器械。</p><p><strong>可比较</strong>尽量沿用上次的角度、距离和光线，不需要为了拍齐照片勉强犬只。</p></div>
    <p class="photo-safety">出现疼痛、抗拒、出血或咬伤风险时停止拍摄。已有症状可先填写清单，不等待补拍后再联系医院。</p>
    <p v-if="loading" role="status">正在查找上次记录…</p>
    <p v-if="error" class="workflow-error" role="status">{{error}} <button type="button" @click="load">重试</button></p>
    <p v-if="previous" class="previous-caption">上次记录：{{displayDate(previous.created_at)}}。以下原图仅帮助保持角度，不表示当时口腔健康。</p>
    <div class="angle-grid"><article v-for="angle in angles" :key="angle.view"><h3>{{angle.name}}</h3><p>{{angle.instruction}}</p><PrivatePhoto v-if="previous" :image-id="previousId(angle.view)" :alt="`上次${angle.name}口腔记录，仅供拍摄角度参考`"/></article></div>
  </section>
</template>

<style scoped>
.photo-basics{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px}.photo-basics p{margin:0;font-size:15px;color:var(--muted,#52685d)}.photo-basics strong{display:block;font-size:16px;color:var(--ink,#203d37);margin-bottom:5px}.photo-safety{font-size:15px;border-left:3px solid var(--danger,#9e342d);padding:8px 12px;background:var(--paper,#fff)}.angle-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px;margin-top:18px}.angle-grid article{min-width:0;border-top:1px solid var(--border,#c9d8d1);padding-top:12px}.angle-grid h3{font-size:17px;line-height:1.5;margin:0}.angle-grid p{font-size:14px;line-height:1.7;margin:6px 0 12px}.previous-caption{font-size:14px;color:var(--muted,#52685d)}@media(max-width:700px){.photo-basics,.angle-grid{grid-template-columns:minmax(0,1fr)}.angle-grid article{display:grid;grid-template-columns:1fr}.angle-grid :deep(.private-photo){max-width:560px}}
</style>
