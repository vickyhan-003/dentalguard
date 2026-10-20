import {describe,expect,it} from 'vitest';
import {createSSRApp} from 'vue';
import {renderToString} from 'vue/server-renderer';
import CareChapter from './CareChapter.vue';

describe('护理手册章节',()=>{
  it('介绍与详细步骤分区，完整保留观察、禁忌和就医提示',async()=>{
    const item={id:'care-test',title:'看起来正常不等于没有问题',summary:'本次可见范围有限',why:'牙龈下病变需要专业检查',image:'/test.jpg',alt:'影像检查示意图',steps:['固定角度记录','携带记录就诊'],observe:['留意进食变化'],avoid:['不自行使用人用止痛药'],seek_help:'持续疼痛时联系兽医'};
    const html=await renderToString(createSSRApp(CareChapter,{item}));
    expect(html).toContain('id="care-test"');
    const intro=html.split('class="manual-chapter-details"')[0];
    expect(intro).toContain('影像检查示意图');
    expect(intro).toContain(item.why);
    expect(intro).not.toContain(item.steps[0]);
    for(const content of [...item.steps,...item.observe,...item.avoid,item.seek_help])expect(html).toContain(content);
    expect(html).toContain('class="manual-chapter-help"');
  });
});
