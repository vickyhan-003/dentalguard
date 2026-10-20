import {describe,it,expect} from 'vitest';
import {createSSRApp} from 'vue';
import {renderToString} from 'vue/server-renderer';
import ReportEvidence from './ReportEvidence.vue';
import ReportNextSteps from './ReportNextSteps.vue';
import {reportPresentation} from './reportPresentation';

describe('报告来源与后续路径',()=>{
  it.each(['demo','unavailable','incomplete','not_started'])('不把 %s 显示成无异常',state=>{
    const view=reportPresentation({image_analysis_state:state,analysis_provider:state==='demo'?'mock':'compatible',risk_level:'green',initial_screening:'未发现明显异常'});
    expect(view.real).toBe(false);
    expect(view.initial).not.toBe('未发现明显异常');
  });
  it('真实完整观察仍保留有限的初筛提示',()=>{
    expect(reportPresentation({image_analysis_state:'complete',analysis_provider:'compatible',risk_level:'green',initial_screening:'未发现明显异常'}).initial).toBe('未发现明显异常');
  });
  it('示例明确非病例且不提供私人护理入口',async()=>{
    const report={is_demo:true,image_analysis_state:'complete',analysis_provider:'mock'};
    const evidence=await renderToString(createSSRApp(ReportEvidence,{report}));
    const actions=await renderToString(createSSRApp(ReportNextSteps,{report}));
    expect(evidence).toContain('合成案例演示');
    expect(evidence).toContain('不是实际病例');
    expect(actions).toContain('为我的宠物开始筛查');
    expect(actions).not.toContain('记录今天的护理');
  });
  it('红旗优先医院并说明记录已保存',async()=>{
    const html=await renderToString(createSSRApp(ReportNextSteps,{report:{risk_level:'red',pet:{name:'测试犬'}}}));
    expect(html).toContain('本次记录已保存到测试犬');
    expect(html.indexOf('查找医院')).toBeLessThan(html.indexOf('准备就诊单'));
    expect(html).toContain('不要等待护理或复拍后再就诊');
    expect(html).toContain('安排复查待办');
  });
});
