<script setup lang="ts">
import {computed} from 'vue';
import {reportPresentation} from './reportPresentation';
const props=defineProps<{report:any}>();
const view=computed(()=>reportPresentation(props.report));
</script>
<template><section class="evidence-notice" aria-label="本次报告的信息来源"><h2>{{view.heading}}</h2><p>{{view.detail}}</p><dl><div><dt>照片资料</dt><dd>{{view.real?'已返回图片观察，仍有观察局限':'无可用的完整真实图片结论'}}</dd></div><div><dt>症状资料</dt><dd>{{view.demo?'示例设定，非主人实际报告':'主人勾选或补充，不是 AI 识别'}}</dd></div><div><dt>行动参考</dt><dd>按记录的信号与规则整理，不是兽医诊断</dd></div></dl></section></template>
<style scoped>.evidence-notice{background:var(--surface,#eef4f1);padding:18px;margin:0 0 20px;color:var(--ink,#203d37)}.evidence-notice h2{font-size:19px;margin:0 0 8px}.evidence-notice p{font-size:15px;line-height:1.75}.evidence-notice dl{margin:12px 0 0;display:grid;gap:10px}.evidence-notice dl>div{display:grid;grid-template-columns:5em minmax(0,1fr);gap:12px;font-size:14px;line-height:1.7}.evidence-notice dt{font-weight:600}.evidence-notice dd{margin:0;overflow-wrap:break-word}</style>
