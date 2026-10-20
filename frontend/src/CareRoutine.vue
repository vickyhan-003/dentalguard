<script setup lang="ts">
import {reactive,ref,watch} from 'vue';
import {api} from './api';
import {localDate} from './workflow';
const props=defineProps<{dogId:number}>();
const mode=ref('brushing'),logs=ref<any[]>([]),loading=ref(false),saving=ref(false),error=ref(''),message=ref('');
const methods:Record<string,string>={sniff:'嗅闻工具',toothpaste:'尝试宠物牙膏',short_brush:'短时刷牙',alternative:'使用已核对的替代用品',rest:'今天暂停／休息'};
const form=reactive({date:localDate(),method:'sniff',notes:''});let request=0;
async function load(){const current=++request;loading.value=true;error.value='';try{const {data}=await api.get(`/dogs/${props.dogId}/care-logs`);if(current===request)logs.value=data}catch{if(current===request)error.value='护理记录未能加载，请重试。'}finally{if(current===request)loading.value=false}}
watch(()=>props.dogId,()=>{logs.value=[];message.value='';load()},{immediate:true});
async function save(){if(saving.value)return;saving.value=true;message.value='';error.value='';try{await api.post(`/dogs/${props.dogId}/care-logs`,{...form,notes:form.notes.trim()});form.notes='';await load();message.value='已记下今天的情况。暂停也是有效记录，不需要补打卡。'}catch{error.value='没有保存成功，填写的内容已保留，请重试。'}finally{saving.value=false}}
</script>

<template>
  <section class="care-routine workflow-section" aria-labelledby="care-routine-heading">
    <h2 id="care-routine-heading">选择今天做得到的护理</h2>
    <p>先尊重犬只的舒适和接受程度，不要求一次完成。已疼痛、出血、松动或明显抗拒时停止口腔操作并联系兽医，不能靠加大刷牙力度处理。</p>
    <div class="routine-switch" role="group" aria-label="选择护理方式"><button type="button" :aria-pressed="mode==='brushing'" @click="mode='brushing'">逐步适应刷牙</button><button type="button" :aria-pressed="mode==='alternative'" @click="mode='alternative'">暂时难以刷牙</button></div>
    <ol v-if="mode==='brushing'" class="routine-steps"><li><strong>先嗅闻</strong><p>让犬只在安静环境认识软毛小牙刷和宠物牙膏；短暂接近后结束，不强行碰嘴。</p></li><li><strong>再尝试牙膏</strong><p>愿意接受时，少量尝试犬用牙膏。不要用人用牙膏；不喜欢就回到上一步。</p></li><li><strong>短时刷外侧</strong><p>在不疼痛、愿意接受的前提下轻抬唇缘，从外侧后牙开始轻柔刷几秒，逐渐延长；不强刷内侧，不追求一次刷完。</p></li></ol>
    <div v-else class="alternative-options"><p><strong>刷牙是控制牙菌斑的重要家庭方法。</strong>暂时做不到，可以和兽医核对适合的辅助用品，而不是完全放弃护理。</p><ul><li>洁牙零食：核对犬用型号、体型和适用条件，留意咀嚼能力与热量。</li><li>饮水添加剂：按具体产品说明使用，观察是否影响饮水量。</li><li>口腔凝胶或喷剂：核对具体型号是否获得接受，以及使用时能否安全接触口周。</li></ul><p>VOHC 接受的是具体产品及其牙菌斑／牙结石控制声明，不代表所有同类产品有效，也不代表适合每只犬。这里不把各类产品统一排名，更不以用品替代就诊。</p><a href="https://vohc.org/accepted-products/" target="_blank" rel="noopener noreferrer">查看 VOHC 犬用接受产品清单 ↗</a></div>
    <p v-if="error" class="workflow-error" role="alert">{{error}} <button type="button" :disabled="loading" @click="load">重新加载记录</button></p><p v-if="message" role="status">{{message}}</p>
    <form class="workflow-form" @submit.prevent="save"><label>记录日期<input v-model="form.date" type="date" :max="localDate()" required></label><label>今天做到了哪一步<select v-model="form.method"><option v-for="(label,key) in methods" :key="key" :value="key">{{label}}</option></select></label><label class="full">接受程度与变化<textarea v-model="form.notes" maxlength="1000" rows="2" placeholder="例如：愿意闻牙刷，碰到右侧嘴角就躲开，于是停止。"/></label><button type="submit" class="workflow-primary" :disabled="saving">{{saving?'保存中…':'保存护理记录'}}</button></form>
    <p v-if="loading" role="status">正在读取记录…</p><p v-else-if="!logs.length">还没有护理记录。只记下做得到的部分即可。</p><details v-else class="routine-history"><summary>最近的护理记录（{{logs.length}} 条，最多显示 90 条）</summary><ul><li v-for="log in logs" :key="log.id"><strong>{{log.date}} · {{methods[log.method]||log.method}}</strong><p v-if="log.notes">{{log.notes}}</p></li></ul></details>
    <p class="care-reference">家庭护理参考：<a href="https://www.aaha.org/resources/2019-aaha-dental-care-guidelines-for-dogs-and-cats/recommending-products/" target="_blank" rel="noopener noreferrer">AAHA 牙科护理指南</a>。护理内容不替代个体化兽医建议。</p>
  </section>
</template>

<style scoped>
.routine-switch{display:flex;gap:10px;flex-wrap:wrap;margin:18px 0}.routine-switch button[aria-pressed=true]{background:var(--field,#16554e);border-color:var(--field,#16554e);color:#fff}.routine-steps{list-style:none;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));counter-reset:steps;gap:22px;padding:0;margin:24px 0}.routine-steps li{counter-increment:steps;border-top:2px solid var(--border,#c9d8d1);padding-top:12px}.routine-steps strong{font-size:17px;line-height:1.6}.routine-steps strong::before{content:counter(steps) ' / ';font-variant-numeric:tabular-nums;color:var(--muted,#52685d)}.routine-steps p,.alternative-options p,.alternative-options li{font-size:15px;line-height:1.8}.routine-steps p{margin:8px 0}.alternative-options{background:var(--surface,#eef4f1);padding:16px 20px;border-radius:4px}.alternative-options a,.care-reference a{color:var(--field,#16554e);text-underline-offset:3px}.alternative-options a{display:inline-flex;align-items:center;min-height:44px;font-weight:600}.alternative-options ul{padding-left:20px}.routine-history summary{cursor:pointer;min-height:44px;line-height:1.7;padding:10px 0}.routine-history ul{padding:0;list-style:none}.routine-history li{border-top:1px solid var(--border,#c9d8d1);padding:12px 0;font-size:14px}.routine-history li p{white-space:pre-wrap;margin:5px 0;overflow-wrap:anywhere}.care-reference{font-size:14px;color:var(--muted,#52685d)}@media(max-width:700px){.routine-steps{grid-template-columns:minmax(0,1fr);gap:16px}.routine-switch button{flex:1;min-width:150px}}
</style>
