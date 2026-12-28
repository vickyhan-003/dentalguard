<script setup lang="ts">
import {ref,watch} from 'vue';
import {api} from './api';
import {displayDate} from './workflow';
import PrivatePhoto from './PrivatePhoto.vue';
const props=defineProps<{dogId:number,screeningId?:number}>();
const previous=ref<any>(),loading=ref(false),error=ref('');
const angles=[
  {view:'front',name:'正面门齿',position:'面对犬只，从鼻子正前方拍',target:'露出前方小门齿、两侧尖犬齿及牙龈边缘',instruction:'镜头与门齿平齐。犬牙保持在画面中央，不要只拍到鼻子。'},
  {view:'left',name:'犬只左侧牙列',position:'站在犬只自身的左侧拍',target:'露出左侧尖犬齿、外侧前臼齿与牙龈交界',instruction:'轻抬左侧唇缘，镜头对准牙列侧面，不要从正面斜拍。'},
  {view:'right',name:'犬只右侧牙列',position:'站在犬只自身的右侧拍',target:'露出右侧尖犬齿、外侧前臼齿与牙龈交界',instruction:'换到另一侧，以相近距离和光线拍摄，不要镜像翻转左侧照片。'}
];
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
    <div class="angle-grid"><article v-for="angle in angles" :key="angle.view" :class="`angle-${angle.view}`">
      <div class="angle-figure" aria-hidden="true">
        <svg viewBox="0 0 240 125" role="presentation"><path class="head" d="M73 25 50 9 42 57c-11 14-14 32-6 45 15 19 62 18 84 18s69 1 84-18c8-13 5-31-6-45l-8-48-23 16c-30-13-64-13-94 0Z"/><path class="muzzle" d="M76 65c14-12 74-12 88 0 8 9 8 32-7 39-19 9-55 9-74 0-15-7-15-30-7-39Z"/><ellipse cx="120" cy="62" rx="17" ry="10"/><path d="M120 73v14m-25 6c12 8 38 8 50 0" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round"/></svg>
        <span class="camera-marker">镜头</span><span class="target-marker">拍摄区域</span>
      </div>
      <h3>{{angle.name}}</h3><p class="angle-position">{{angle.position}}</p><p><strong>画面里要有：</strong>{{angle.target}}</p><p>{{angle.instruction}}</p>
      <PrivatePhoto v-if="previous" :image-id="previousId(angle.view)" :alt="`上次${angle.name}口腔记录，仅供拍摄角度参考`"/>
    </article></div>
    <p class="angle-reminder">左右以犬只自身为准；站在犬只左边拍的是左侧，站在右边拍的是右侧。前牙较小、犬齿较尖，侧面应能看到后方牙列。</p>
  </section>
</template>

<style scoped>
.photo-basics{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:18px}.photo-basics p{margin:0;font-size:15px;color:var(--muted,#52685d)}.photo-basics strong{display:block;font-size:16px;color:var(--ink,#203d37);margin-bottom:5px}.photo-safety{font-size:15px;border-left:3px solid var(--danger,#9e342d);padding:8px 12px;background:var(--paper,#fff)}.angle-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:16px;margin-top:18px}.angle-grid article{min-width:0;border-top:1px solid var(--border,#c9d8d1);padding-top:12px}.angle-grid h3{font-size:17px;line-height:1.5;margin:14px 0 0}.angle-grid p{font-size:14px;line-height:1.6;margin:6px 0 10px}.angle-grid .angle-position{font-size:16px;font-weight:700;color:var(--ink,#203d37)}.angle-figure{height:148px;position:relative;background:#edf4f0;overflow:hidden}.angle-figure svg{display:block;width:210px;height:125px;margin:auto;color:#244c43}.angle-figure .head{fill:#c5d7cc;stroke:#41675b;stroke-width:2}.angle-figure .muzzle{fill:#fff;stroke:#41675b;stroke-width:2}.camera-marker,.target-marker{position:absolute;font-size:12px;font-weight:700}.camera-marker{bottom:6px;left:10px;color:#52685d}.target-marker{bottom:6px;right:10px;color:#16554e}.angle-figure:after{content:"";position:absolute;left:calc(50% - 28px);top:68px;width:56px;height:42px;border:3px solid #1c806a;border-radius:30px;pointer-events:none}.angle-left .angle-figure:after{left:calc(50% - 67px);top:72px;width:55px}.angle-right .angle-figure:after{left:calc(50% + 12px);top:72px;width:55px}.angle-reminder{font-size:15px;color:#244c43;background:#edf4f0;padding:10px 14px;margin-top:16px}.previous-caption{font-size:14px;color:var(--muted,#52685d)}@media(max-width:700px){.photo-basics,.angle-grid{grid-template-columns:minmax(0,1fr)}.angle-grid article{display:block}.angle-grid :deep(.private-photo){max-width:560px}}
</style>
