<script setup lang="ts">
import {ref,watch,onUnmounted} from 'vue';import {api} from './api';
const props=defineProps<{imageId?:number,alt:string}>();const url=ref(''),state=ref('');let activeUrl='';
watch(()=>props.imageId,async(id,_,cleanup)=>{const controller=new AbortController();cleanup(()=>controller.abort());if(activeUrl)URL.revokeObjectURL(activeUrl);activeUrl='';url.value='';if(!id){state.value='该角度未上传';return}state.value='照片加载中…';try{const r=await api.get(`/images/${id}/content`,{responseType:'blob',signal:controller.signal});if(controller.signal.aborted)return;activeUrl=URL.createObjectURL(r.data);url.value=activeUrl;state.value=''}catch{if(!controller.signal.aborted)state.value='原照片暂不可用'}},{immediate:true});
onUnmounted(()=>{if(activeUrl)URL.revokeObjectURL(activeUrl)});
</script>
<template><figure class="private-photo"><img v-if="url" :src="url" :alt="alt"><p v-else role="status">{{state}}</p></figure></template>
<style scoped>.private-photo{margin:0;aspect-ratio:4/3;background:#f1f4f2;display:grid;place-items:center;overflow:hidden;border:1px solid #d6dfda;border-radius:4px}.private-photo img{display:block;width:100%;height:100%;object-fit:contain}.private-photo p{padding:16px;color:#52685d;font-size:14px}</style>
