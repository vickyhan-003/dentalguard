<script setup lang="ts">
import {ref} from 'vue';import {api} from './api';import {ElMessage} from 'element-plus';import {signalLabels,trendLabels,displayDate} from './workflow';
const props=defineProps<{report:any}>();const busy=ref(false);
async function print(){
 if(busy.value)return;busy.value=true;const frame=document.createElement('iframe');frame.title='就诊单打印预览';frame.style.cssText='position:fixed;left:-10000px;width:800px;height:1000px;border:0';document.body.appendChild(frame);
 const urls:string[]=[];let cleanup=()=>{urls.forEach(URL.revokeObjectURL);frame.remove()};
 try{
  const doc=frame.contentDocument!,win=frame.contentWindow!;
  doc.open();doc.write('<!doctype html><html lang="zh-CN"><head><title>宠物就诊准备单</title><style>@page{size:portrait;margin:18mm}body{font:11pt/1.6 "SimSun","Songti SC",serif;color:#000;margin:0;background:white}h1{font-size:18pt;margin:0 0 14pt}h2{font-size:13pt;margin:18pt 0 8pt;break-after:avoid}p{margin:6pt 0;white-space:pre-wrap;overflow-wrap:anywhere}table{border-collapse:collapse;width:100%;margin:10pt 0}td,th{border:1px solid #bbb;padding:6pt;text-align:left;font-weight:normal}th{background:#eee}figure{margin:12pt 0;break-inside:avoid}img{display:block;max-width:100%;max-height:85mm;object-fit:contain}figcaption{margin:4pt 0}small{font-size:10pt}</style></head><body></body></html>');doc.close();
  const body=doc.body,r=props.report,p=r.pet||{},v=r.visit_preparation||{};
  function text(tag:string,value:string){const el=doc.createElement(tag);el.textContent=value;body.appendChild(el);return el}
  function field(label:string,value:any){text('p',`${label}：${value===undefined||value===null||value===''?'未填写':value}`)}
  text('h1','宠物就诊准备单');text('p','供主人与兽医沟通。主人观察、系统图片观察和转录的原医院记录分别列出，不作为诊断证明。');
  text('h2','宠物基本信息');field('名字',p.name);field('品种',p.breed);field('出生日期',p.birth_date);field('性别',({male:'公',female:'母',unknown:'未填写'} as any)[p.sex]);field('绝育情况',({neutered:'已绝育',intact:'未绝育',yes:'已绝育',no:'未绝育',unknown:'未填写'} as any)[p.neuter_status]);field('体重',p.weight_kg?`${p.weight_kg} kg`:null);field('本次记录日期',displayDate(r.created_at));field('最近洁牙日期',p.last_cleaning_date);field('记录编号',r.id);
  text('h2','主人描述');field('主诉',v.chief_complaint);field('首次发现日期',v.onset_date);field('持续天数',r.duration_days);field('变化过程',v.progression);
  const table=doc.createElement('table');body.appendChild(table);const header=table.insertRow();for(const name of ['可观察信号','本次填写']){const cell=doc.createElement('th');cell.textContent=name;header.appendChild(cell)}
  for(const [key,label] of Object.entries(signalLabels)){const row=table.insertRow();row.insertCell().textContent=label;row.insertCell().textContent=r.user_symptoms.includes(key)?'已勾选':'未勾选'}
  text('p','未勾选不代表检查正常。');field('主人观察的牙龈发红范围',trendLabels[r.owner_trends?.gum_redness]||'未观察或不确定');field('主人观察的牙面沉积',trendLabels[r.owner_trends?.deposit_extent]||'未观察或不确定');
  text('h2','病史与近期变化');field('全身病史',p.medical_notes);field('既往牙科史',p.dental_history);field('当前用药与过敏',v.medications);field('食欲与进食',v.appetite);field('近期体重变化',v.weight_change);field('饮水变化',v.water_change);
  text('h2','想问兽医的问题');(v.questions?.length?v.questions:['未填写']).forEach((q:string,i:number)=>field(String(i+1),q));
  text('h2','图片初筛记录');field('初筛提示',r.initial_screening);field('建议行动',r.recommended_action);if(!['demo','unavailable'].includes(r.image_analysis_state))for(const f of r.visible_findings)field(f.location||'照片可见观察',f.evidence);text('p','AI初筛不能替代兽医口腔检查，不能判断牙龈下方附着丧失和骨丢失。');
  if(r.followup?.diagnosis){text('h2','主人转录的就诊记录');field('兽医告知的诊断',({gingivitis:'牙龈炎',periodontal:'牙周病',fracture:'牙齿断裂',mass:'口腔肿块或病变',other:'其他或待明确'} as any)[r.followup.diagnosis]);field('原医院医嘱',r.followup.vet_notes);text('p','此项由主人转录，未与医院核验。')}
  text('h2','照片附件');text('p','方向按上传槽位标记。记录日期不等于拍摄日期；本次没有单独记录照片拍摄时间。');
  for(const [view,label] of Object.entries({front:'正面门齿',left:'左侧牙列',right:'右侧牙列'})){
   const photo=r.photos?.find((i:any)=>i.view===view);if(!photo){field(label,'未上传');continue}
   try{const response=await api.get(`/images/${photo.id}/content`,{responseType:'blob'});const url=URL.createObjectURL(response.data);urls.push(url);const figure=doc.createElement('figure'),caption=doc.createElement('figcaption'),img=doc.createElement('img');caption.textContent=label+' · 本次上传照片';img.alt=caption.textContent;img.src=url;figure.append(caption,img);body.appendChild(figure);await img.decode()}catch{field(label,'原图片暂不可用，请单独携带原图')}
  }
  await doc.fonts.ready;win.addEventListener('afterprint',cleanup,{once:true});win.focus();win.print();setTimeout(cleanup,60000);
 }catch{cleanup();ElMessage.error('打印准备未完成，请重试或下载 Word')}finally{busy.value=false}
}
defineExpose({print});
</script>
<template><span v-if="busy" role="status" class="print-progress">正在整理就诊单和照片…</span></template>
<style scoped>.print-progress{display:block;margin:16px 0;font-size:14px}</style>
