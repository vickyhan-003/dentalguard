<script setup lang="ts">
import {ref,watch} from 'vue'
import {api} from './api'
const props=defineProps<{id:number}>()
const state=ref('loading')
const views=ref<Record<string,Record<string,number|null>>>({})
const labels:Record<string,string>={front:'正面',left:'左侧',right:'右侧',usable:'画质可判读',visible_deposit:'黄褐色沉积',gingival_redness:'龈缘发红',visible_mass:'局部隆起',visible_bleeding:'可见血迹',crown_defect:'牙冠缺口'}
watch(()=>props.id,async(id,_,onCleanup)=>{
  let active=true
  onCleanup(()=>{active=false})
  state.value='loading'
  views.value={}
  try{
    const {data}=await api.post('/screenings/'+id+'/model-preview')
    if(active){state.value=data.state;views.value=data.views??{}}
  }catch{if(active)state.value='unavailable'}
},{immediate:true})
</script>
<template>
  <section class="model-preview">
    <h2>本地模型观察</h2>
    <p>合成数据训练的模型分数，仅供演示参考。</p>
    <p v-if="state==='loading'" role="status">正在分析已上传照片…</p>
    <p v-else-if="state==='no_images'">当前报告没有可读取的照片。</p>
    <p v-else-if="state==='unavailable'">本地模型暂时不可用。</p>
    <details v-for="(scores,view) in views" :key="view" open>
      <summary>{{ labels[view] }} · {{ scores.usable !== null && scores.usable >= 0.5 ? '通过模型画质门' : '建议补拍' }}</summary>
      <dl><div v-for="(score,key) in scores" :key="key"><dt>{{ labels[key] }}</dt><dd>{{ score === null ? '—' : score.toFixed(3) }}</dd></div></dl>
    </details>
  </section>
</template>
<style scoped>
.model-preview{margin:18px 0;padding:18px;background:#edf3ef;border-radius:10px}
.model-preview summary{cursor:pointer;font-weight:650;padding:8px 0}
.model-preview dl{display:flex;gap:10px 20px;flex-wrap:wrap;margin:4px 0 12px}
.model-preview dd{margin:0;font-variant-numeric:tabular-nums}
</style>
