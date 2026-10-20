<script setup lang="ts">
type Chapter={id:string,title:string,summary:string,why:string,image:string,alt:string,steps:string[],observe:string[],avoid:string[],seek_help:string};
defineProps<{item:Chapter}>();
</script>

<template>
  <article :id="item.id" class="manual-chapter">
    <div class="manual-chapter-intro">
      <figure class="manual-chapter-photo">
        <img :src="item.image" width="1400" height="1050" :alt="item.alt" loading="lazy">
        <figcaption>护理场景示意图</figcaption>
      </figure>
      <div class="manual-chapter-overview">
        <h2>{{item.title}}</h2>
        <p class="manual-chapter-summary">{{item.summary}}</p>
        <section><h3>为什么值得注意</h3><p>{{item.why}}</p></section>
      </div>
    </div>
    <div class="manual-chapter-details">
      <section class="manual-chapter-steps"><h3>可以照着做</h3><ol><li v-for="step in item.steps" :key="step">{{step}}</li></ol></section>
      <div class="manual-chapter-notes">
        <section><h3>观察这些变化</h3><ul><li v-for="note in item.observe" :key="note">{{note}}</li></ul></section>
        <section><h3>不要这样做</h3><ul><li v-for="note in item.avoid" :key="note">{{note}}</li></ul></section>
      </div>
    </div>
    <aside class="manual-chapter-help"><h3>停止家庭护理并联系兽医</h3><p>{{item.seek_help}}</p></aside>
  </article>
</template>

<style scoped>
.manual-chapter{width:min(var(--page),calc(100% - var(--gutter)*2));margin:0 auto 56px;padding:28px;background:var(--paper);border-radius:18px;scroll-margin-top:56px;min-width:0}
.manual-chapter-intro{display:grid;grid-template-columns:minmax(0,.95fr) minmax(0,1.05fr);align-items:center;gap:32px}
.manual-chapter-photo{margin:0;min-width:0}
.manual-chapter-photo img{display:block;width:100%;height:auto;aspect-ratio:16/10;object-fit:cover;border-radius:10px}
.manual-chapter-photo figcaption{margin-top:8px;color:var(--muted);font-size:12px;line-height:1.5}
.manual-chapter-overview{min-width:0}
.manual-chapter h2{font-size:28px;line-height:1.45;margin:0 0 16px;max-width:none;text-wrap:balance}
.manual-chapter h3{font-size:20px;line-height:1.5;margin:0 0 12px}
.manual-chapter p,.manual-chapter li{font-size:16px;line-height:1.8;word-break:normal;overflow-wrap:break-word}
.manual-chapter p{margin:0}
.manual-chapter .manual-chapter-summary{font-size:17px;margin-bottom:24px}
.manual-chapter-details{display:grid;grid-template-columns:minmax(0,1.15fr) minmax(0,1fr);align-items:start;gap:32px;margin-top:28px}
.manual-chapter-steps{padding:20px 0;min-width:0}
.manual-chapter-steps ol{padding-left:1.4em;margin:0;max-width:none}
.manual-chapter-steps li{padding-left:6px;margin-bottom:12px}
.manual-chapter-steps li:last-child{margin-bottom:0}
.manual-chapter-notes{display:grid;gap:16px;min-width:0}
.manual-chapter-notes section{padding:20px;background:var(--bg);border-radius:10px;min-width:0}
.manual-chapter-notes ul{padding-left:1.2em;margin:0}
.manual-chapter-help{margin-top:24px;padding:20px 24px;background:var(--danger);color:#fff;border-radius:10px}
.manual-chapter-help h3{font-size:18px;margin-bottom:8px}
@media(max-width:800px){.manual-chapter{padding:24px;scroll-margin-top:20px}.manual-chapter-intro{grid-template-columns:1fr;gap:24px}.manual-chapter-details{grid-template-columns:1fr;gap:20px;margin-top:24px}.manual-chapter-steps{padding:0}.manual-chapter-notes{grid-template-columns:1fr 1fr}.manual-chapter-photo img{aspect-ratio:16/9}.manual-chapter h2{font-size:26px}}
@media(max-width:560px){.manual-chapter{width:calc(100% - 32px);padding:20px;margin-bottom:32px}.manual-chapter-intro{gap:20px}.manual-chapter h2{font-size:24px}.manual-chapter-notes{grid-template-columns:1fr}.manual-chapter-notes section,.manual-chapter-help{padding:18px}.manual-chapter .manual-chapter-summary{font-size:16px;margin-bottom:20px}}
</style>
