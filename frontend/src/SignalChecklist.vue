<script setup lang="ts">
import {signalLabels} from './workflow';
defineProps<{model:any}>();
const explanations:Record<string,string>={
  halitosis:'持续或加重的口臭值得检查，通常不是正常的“老狗味”。',
  rotten_breath:'记录气味何时明显改变，不用靠近口腔反复闻。',
  oral_pain:'躲避平时能接受的触碰，可能是在表达不适；不要强行测试。',
  unilateral_chewing:'总用同一侧吃东西，不应简单归因于年龄。',
  food_shifting:'观察食物是否反复被移向另一侧，或伴随掉食、停顿。',
  bleeding:'记下出现的位置、次数和大致量，不要反复拨弄出血处。',
  drooling:'与平时相比是否增加，是否伴有气味、血色或吞咽变化。',
  food_difficulty:'咀嚼变慢并放弃硬食，不是理所当然的衰老表现。',
  appetite_decrease:'记录实际进食量与平时的差别；食欲变化也可能涉及全身问题。',
  weight_loss:'记录称重日期和数值，尽量使用同一台秤比较。',
  visible_deposits:'黄褐色沉积值得记录，但多少不能代表牙龈下病变的程度。',
  loose_teeth:'只勾选已自然观察到的松动，不要用手或器械摇牙确认。',
  facial_swelling:'记录出现时间与位置，不要挤压或自行挑破。',
  visible_mass:'拍下安全可见的位置并记录变化，照片不能确定肿块性质。',
  traumatic_fracture:'说明外伤经过和发生时间，不要自行拔除或处理断牙。',
  cannot_eat_or_drink:'区分不愿吃与想吃却吃不下，并立即联系医院说明情况。',
  breathing_abnormal:'属于需要立即联系医院说明的情况，不等待拍照或 AI 回答。',
};
</script>

<template>
  <section class="signal-checklist workflow-section" aria-labelledby="signal-heading">
    <h2 id="signal-heading">在家观察到哪些变化？</h2>
    <p class="signal-intro">只勾选实际观察到的情况。不确定可以先不勾选，并在就诊时说明。口臭、单侧咀嚼、放弃硬食不应直接当作正常衰老。</p>
    <div class="signal-grid">
      <label v-for="(label,key) in signalLabels" :key="key" class="signal-item" :class="{selected:model[key]}">
        <input v-model="model[key]" type="checkbox">
        <span><strong>{{label}}</strong><small>{{explanations[key]}}</small></span>
      </label>
    </div>
    <div class="workflow-form trend-inputs">
      <label>安全可见范围内的牙龈变化<select v-model="model.gum_redness"><option value="unknown">未观察或不确定</option><option value="not_noticed">未注意到明显变化</option><option value="local">局部边缘发红</option><option value="expanded">相比以往发红范围扩大</option></select></label>
      <label>安全可见范围内的牙面沉积<select v-model="model.deposit_extent"><option value="unknown">未观察或不确定</option><option value="not_noticed">未注意到明显变化</option><option value="mild">轻微可见沉积</option><option value="obvious">明显可见沉积</option></select></label>
    </div>
    <p class="signal-note">这些是主人观察记录，不是临床分期。照片和清单不能判断牙龈下方附着丧失或骨丢失；确诊需要兽医牙周探诊与口腔 X 线检查。</p>
  </section>
</template>

<style scoped>
.signal-checklist{--signal-line:var(--border,#c9d8d1);--signal-tint:var(--surface,#eef4f1)}.signal-intro{max-width:70em;color:var(--muted,#52685d)}.signal-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px 18px}.signal-item{display:flex;align-items:flex-start;gap:12px;min-height:76px;padding:14px;border:1px solid var(--signal-line);border-radius:5px;cursor:pointer;background:var(--paper,#fff);transition:background-color .12s,border-color .12s}.signal-item.selected{background:var(--signal-tint);border-color:var(--field-soft,#397969)}.signal-item input{flex:none;width:19px;height:19px;margin:3px 0 0;accent-color:var(--field,#16554e)}.signal-item span{min-width:0}.signal-item strong{display:block;font-size:16px;font-weight:600;line-height:1.55}.signal-item small{display:block;color:var(--muted,#52685d);font-size:14px;line-height:1.65;margin-top:4px}.signal-note{font-size:14px;color:var(--muted,#52685d);padding-left:12px;border-left:3px solid var(--signal-line)}.signal-item:focus-within{outline:3px solid var(--field-soft,#397969);outline-offset:2px}.trend-inputs{margin-top:22px}@media(max-width:700px){.signal-grid{grid-template-columns:minmax(0,1fr)}}@media(prefers-reduced-motion:reduce){.signal-item{transition:none}}
</style>
