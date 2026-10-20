<script setup lang="ts">
import {computed,ref,watch} from 'vue';
import PrivatePhoto from './PrivatePhoto.vue';
import {displayDate,signalLabels,trendLabels} from './workflow';
const props=defineProps<{reports:any[]}>();
const first=ref<number>(),second=ref<number>(),view=ref('front');
const completed=computed(()=>props.reports.filter(r=>r.status==='completed').slice().sort((a,b)=>String(a.created_at).localeCompare(String(b.created_at))));
watch(()=>completed.value.map(r=>r.id).join(','),()=>{const all=completed.value;if(!all.some(r=>r.id===first.value))first.value=all[all.length-2]?.id??all[0]?.id;if(!all.some(r=>r.id===second.value))second.value=all[all.length-1]?.id},{immediate:true});
const pair=computed(()=>[completed.value.find(r=>r.id===first.value),completed.value.find(r=>r.id===second.value)]);
const added=computed(()=>pair.value[0]&&pair.value[1]?(pair.value[1].user_symptoms||[]).filter((s:string)=>!(pair.value[0].user_symptoms||[]).includes(s)):[]);
const noLongerChecked=computed(()=>pair.value[0]&&pair.value[1]?(pair.value[0].user_symptoms||[]).filter((s:string)=>!(pair.value[1].user_symptoms||[]).includes(s)):[]);
const chronologic=computed(()=>pair.value[0]&&pair.value[1]&&String(pair.value[0].created_at)<=String(pair.value[1].created_at));
function symptoms(report:any){return (report.user_symptoms||[]).map((s:string)=>signalLabels[s]||s).join('、')||'本次未勾选信号（不等于没有疾病）'}
function imageId(report:any){return report?.photos?.find((p:any)=>p.view===view.value)?.id}
function trend(report:any,key:string){return trendLabels[report.owner_trends?.[key]]||'未观察或不确定'}
</script>

<template>
  <section class="photo-comparison workflow-section" aria-labelledby="comparison-heading">
    <h2 id="comparison-heading">对照两次记录</h2>
    <p>把照片与当时的进食、疼痛和护理记录一起看。角度、光线、拍摄范围不同，不能直接判断好转或加重；这里不做诊断，也不计算改善百分比。</p>
    <p v-if="completed.length<2">至少完成两次记录后，可以并排查看照片和勾选变化。</p>
    <template v-else>
      <div class="workflow-form comparison-controls"><label>较早记录<select v-model="first"><option v-for="r in completed" :key="r.id" :value="r.id">{{displayDate(r.created_at)}} · 记录 {{r.id}}</option></select></label><label>较新记录<select v-model="second"><option v-for="r in completed" :key="r.id" :value="r.id">{{displayDate(r.created_at)}} · 记录 {{r.id}}</option></select></label><label class="full">查看角度<select v-model="view"><option value="front">正面</option><option value="left">犬只左侧</option><option value="right">犬只右侧</option></select></label></div>
      <p v-if="first===second||!chronologic" class="workflow-error">请选择不同记录，并把较早的一次放在左侧，方便理解时间顺序。</p>
      <div class="comparison-pair"><article v-for="(r,index) in pair" :key="index"><template v-if="r"><h3>{{index===0?'较早记录':'较新记录'}}</h3><p class="comparison-date">{{displayDate(r.created_at)}}</p><PrivatePhoto :image-id="imageId(r)" :alt="`${index===0?'较早':'较新'}口腔原照片，${view==='front'?'正面':view==='left'?'犬只左侧':'犬只右侧'}`"/><dl><dt>主人勾选</dt><dd>{{symptoms(r)}}</dd><dt>主人记录的牙龈</dt><dd>{{trend(r,'gum_redness')}}</dd><dt>主人记录的沉积</dt><dd>{{trend(r,'deposit_extent')}}</dd></dl></template></article></div>
      <div v-if="first!==second&&chronologic" class="check-changes"><p><strong>较新记录新增勾选：</strong>{{added.map((s:string)=>signalLabels[s]||s).join('、')||'无新增'}}</p><p><strong>较新记录未再勾选：</strong>{{noLongerChecked.map((s:string)=>signalLabels[s]||s).join('、')||'无'}}</p><p>未再勾选不代表症状已消失或疾病已治愈；请在就诊沟通单中补充实际经过。</p></div>
    </template>
  </section>
</template>

<style scoped>
.comparison-pair{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:22px}.comparison-pair article{min-width:0}.comparison-pair h3{font-size:17px;line-height:1.5;margin:0}.comparison-date{font-size:14px;color:var(--muted,#52685d);margin:4px 0 10px}.comparison-pair dl{display:grid;grid-template-columns:112px minmax(0,1fr);gap:8px 12px;font-size:14px;line-height:1.75;margin:14px 0}.comparison-pair dt{font-weight:600}.comparison-pair dd{margin:0;overflow-wrap:anywhere}.check-changes{background:var(--surface,#eef4f1);padding:12px 16px;border-radius:4px;margin-top:14px}.check-changes p{font-size:14px;margin:5px 0}.comparison-controls .full select{max-width:280px}@media(max-width:650px){.comparison-pair{grid-template-columns:minmax(0,1fr);gap:24px}.comparison-pair dl{grid-template-columns:100px minmax(0,1fr)}}
</style>
