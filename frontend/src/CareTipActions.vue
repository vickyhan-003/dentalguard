<script setup lang="ts">
defineProps<{index:number,total:number}>();
defineEmits<{open:[],previous:[],next:[]}>();
</script>

<template>
  <div class="care-tip-actions">
    <button type="button" class="primary-action care-tip-read" @click="$emit('open')">展开具体做法</button>
    <div class="care-tip-pagination" role="group" aria-label="切换护理主题">
      <button type="button" aria-label="上一个护理主题" @click="$emit('previous')">上一个</button>
      <span class="care-tip-position" aria-live="polite" aria-atomic="true"><span class="care-tip-sr-only">护理主题：</span>{{index+1}} / {{total}}</span>
      <button type="button" aria-label="下一个护理主题" @click="$emit('next')">下一个</button>
    </div>
  </div>
</template>

<style scoped>
.care-tip-actions{display:flex;align-items:center;flex-wrap:wrap;gap:16px 24px;width:100%;min-width:0;margin-top:24px}
.care-tip-read{flex:0 0 auto;width:auto;min-height:48px;padding:12px 20px;font-size:16px;line-height:1.5;white-space:nowrap}
.care-tip-pagination{display:inline-grid;grid-template-columns:max-content max-content max-content;align-items:center;justify-content:start;gap:12px;flex:0 0 auto;max-width:100%;font-size:16px;line-height:1.5}
.care-tip-pagination>button{display:inline-flex;align-items:center;justify-content:center;width:auto;height:auto;min-width:80px;min-height:48px;margin:0;padding:12px 16px;border:0;border-radius:0;background:var(--surface);color:var(--ink);font:inherit;white-space:nowrap;cursor:pointer}
.care-tip-pagination>button:hover{background:var(--field);color:#fff}
.care-tip-position{display:block;min-width:4ch;text-align:center;white-space:nowrap;font-variant-numeric:tabular-nums;color:var(--muted)}
.care-tip-actions button:focus-visible{outline:3px solid var(--field);outline-offset:4px}
.care-tip-sr-only{position:absolute;width:1px;height:1px;padding:0;margin:-1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}
@media(max-width:620px){.care-tip-actions{flex-direction:column;align-items:stretch;gap:16px}.care-tip-read{width:100%}.care-tip-pagination{align-self:flex-start}}
</style>
