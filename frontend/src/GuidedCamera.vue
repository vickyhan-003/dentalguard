<script setup lang="ts">
import {nextTick,onBeforeUnmount,ref,watch} from 'vue';

type View='front'|'left'|'right';
const props=defineProps<{open:boolean,view:View}>();
const emit=defineEmits<{close:[],capture:[file:File]}>();
const video=ref<HTMLVideoElement>();
const preview=ref('');
const error=ref('');
const busy=ref(false);
let stream:MediaStream|undefined;
const names:Record<View,string>={front:'正面门齿',left:'犬只左侧牙列',right:'犬只右侧牙列'};
const hints:Record<View,string>={front:'正对鼻尖，让小门齿和两侧犬齿落在框内',left:'站在犬只自身左侧，轻抬唇缘，让外侧后牙落在框内',right:'站在犬只自身右侧，轻抬唇缘，让外侧后牙落在框内'};

function stop(){stream?.getTracks().forEach(track=>track.stop());stream=undefined;if(preview.value)URL.revokeObjectURL(preview.value);preview.value='';if(video.value)video.value.srcObject=null}
async function start(){stop();error.value='';if(!navigator.mediaDevices?.getUserMedia){error.value=window.isSecureContext?'此浏览器不支持实时相机，请使用相册上传。':'实时相机需要 HTTPS 或本机 localhost。请使用相册上传，或为网站配置 HTTPS。';return}busy.value=true;try{stream=await navigator.mediaDevices.getUserMedia({audio:false,video:{facingMode:{ideal:'environment'},width:{ideal:1920},height:{ideal:1080}}});await nextTick();if(video.value){video.value.srcObject=stream;await video.value.play()}}catch(e:any){error.value=e?.name==='NotAllowedError'?'相机权限未开启。请在浏览器地址栏允许相机，或使用相册上传。':'无法打开相机。请检查是否被其他应用占用，或使用相册上传。';stop()}finally{busy.value=false}}
function snap(){const v=video.value;if(!v?.videoWidth||!v.videoHeight)return;const canvas=document.createElement('canvas');canvas.width=v.videoWidth;canvas.height=v.videoHeight;canvas.getContext('2d')?.drawImage(v,0,0);canvas.toBlob(blob=>{if(!blob){error.value='拍摄失败，请重试。';return}preview.value=URL.createObjectURL(blob)},'image/jpeg',.9)}
async function confirm(){if(!preview.value)return;busy.value=true;try{const blob=await fetch(preview.value).then(r=>r.blob());emit('capture',new File([blob],`${props.view}-${Date.now()}.jpg`,{type:'image/jpeg'}));close()}catch{error.value='照片处理失败，请重拍。'}finally{busy.value=false}}
function close(){stop();emit('close')}
watch(()=>props.open,open=>{if(open)nextTick(start);else stop()});
onBeforeUnmount(stop);
</script>

<template>
  <Teleport to="body"><div v-if="open" class="guided-camera" role="dialog" aria-modal="true" :aria-label="`拍摄${names[view]}`">
    <div class="camera-top"><div><b>{{names[view]}}</b><p>{{hints[view]}}</p></div><button type="button" aria-label="关闭相机" @click="close">关闭</button></div>
    <div class="camera-stage" :class="`camera-${view}`">
      <video v-show="!preview" ref="video" autoplay muted playsinline aria-label="实时相机画面"/>
      <img v-if="preview" :src="preview" alt="刚拍摄的口腔照片预览">
      <div v-if="!preview&&!error" class="camera-overlay" aria-hidden="true"><span class="camera-target">{{view==='front'?'前牙与两侧犬齿':'犬齿至后牙龈缘'}}</span></div>
      <p v-if="busy&&!preview" class="camera-status" role="status">正在打开相机…</p>
      <p v-if="error" class="camera-error" role="alert">{{error}}</p>
    </div>
    <div class="camera-bottom"><p>轻抬唇缘即可，不要强行张嘴。疼痛、抗拒或出血时立即停止。</p><div><button v-if="preview" type="button" @click="start">重拍</button><button v-if="preview" type="button" class="camera-primary" :disabled="busy" @click="confirm">使用这张照片</button><button v-else type="button" class="camera-primary" :disabled="busy||!!error" @click="snap">拍摄</button></div></div>
  </div></Teleport>
</template>

<style scoped>
.guided-camera{position:fixed;inset:0;z-index:1000;background:#10231f;color:#fff;display:flex;flex-direction:column;padding:env(safe-area-inset-top) 0 env(safe-area-inset-bottom)}.camera-top{display:flex;justify-content:space-between;align-items:start;gap:16px;padding:14px 18px}.camera-top b{font-size:19px}.camera-top p{font-size:14px;line-height:1.5;margin:5px 0 0;color:#e2ece8}.camera-top button,.camera-bottom button{min-height:44px;border:1px solid #b9cec5;border-radius:6px;background:transparent;color:#fff;padding:8px 16px;cursor:pointer}.camera-stage{position:relative;flex:1;min-height:0;background:#060b0a;overflow:hidden}.camera-stage video,.camera-stage img{width:100%;height:100%;object-fit:cover}.camera-overlay{position:absolute;left:50%;top:50%;width:min(82vw,500px);height:min(48vh,280px);transform:translate(-50%,-50%);border:3px solid #d2ef89;border-radius:46% 46% 30% 30%;box-shadow:0 0 0 200vmax #0006;pointer-events:none}.camera-left .camera-overlay,.camera-right .camera-overlay{width:min(80vw,560px);height:min(39vh,230px);border-radius:48% 36% 36% 48%}.camera-right .camera-overlay{transform:translate(-50%,-50%) scaleX(-1)}.camera-target{position:absolute;left:50%;bottom:-39px;transform:translateX(-50%);white-space:nowrap;background:#d2ef89;color:#18382e;padding:6px 10px;border-radius:4px;font-size:13px;font-weight:700}.camera-right .camera-target{transform:translateX(-50%) scaleX(-1)}.camera-status,.camera-error{position:absolute;left:20px;right:20px;top:50%;transform:translateY(-50%);text-align:center;background:#10231fe8;padding:18px;line-height:1.5}.camera-bottom{padding:12px 18px 18px}.camera-bottom p{font-size:13px;line-height:1.45;color:#d8e6df;margin:0 0 12px}.camera-bottom>div{display:flex;justify-content:center;gap:12px}.camera-bottom .camera-primary{background:#bde35b;border-color:#bde35b;color:#173b2e;font-weight:800;min-width:118px}.camera-bottom button:disabled{opacity:.55;cursor:not-allowed}button:focus-visible{outline:3px solid #fff;outline-offset:3px}@media(min-width:800px){.camera-stage{margin:auto;width:min(100%,850px)}.camera-top,.camera-bottom{width:min(100%,850px);margin:auto}}
</style>
