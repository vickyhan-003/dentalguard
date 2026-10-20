import {beforeEach,describe,expect,it,vi} from 'vitest';
import {createSSRApp} from 'vue';
import {renderToString} from 'vue/server-renderer';
import {signalLabels} from './workflow';
import SignalChecklist from './SignalChecklist.vue';
import ScreeningPhotoGuide from './ScreeningPhotoGuide.vue';
import PhotoComparison from './PhotoComparison.vue';
import CareRoutine from './CareRoutine.vue';
import OralSystemGraph from './OralSystemGraph.vue';

const {get}=vi.hoisted(()=>({get:vi.fn()}));
vi.mock('./api',()=>({api:{get,post:vi.fn()}}));
beforeEach(()=>get.mockReset().mockResolvedValue({data:[]}));

describe('主人观察与连续护理组件',()=>{
  it('完整显示 17 项信号与安全边界，不让主人自行分期',async()=>{
    const model=Object.fromEntries(Object.keys(signalLabels).map(key=>[key,false]));
    const html=await renderToString(createSSRApp(SignalChecklist,{model}));
    expect(html.match(/type="checkbox"/g)).toHaveLength(17);
    for(const label of Object.values(signalLabels))expect(html).toContain(label);
    expect(html).toContain('不要用手或器械摇牙确认');
    expect(html).toContain('不应直接当作正常衰老');
    expect(html).toContain('不能判断牙龈下方附着丧失或骨丢失');
    expect(html).not.toContain('可完全逆转');
  });

  it('标准拍摄说明使用犬只自身左右，禁止强行拍摄',async()=>{
    const html=await renderToString(createSSRApp(ScreeningPhotoGuide,{dogId:12,screeningId:20}));
    expect(get).toHaveBeenCalledWith('/dogs/12/timeline');
    expect(html).toContain('犬只自身左侧');
    expect(html).toContain('犬只自身右侧');
    expect(html).toContain('不强行张嘴');
    expect(html).toContain('牙龈交界');
    expect(html).not.toContain('<svg');
  });

  it('只对照已完成记录，呈现原始勾选和定性趋势，不计算好转比例',async()=>{
    const reports=[{id:1,status:'completed',created_at:'2026-10-01T12:00:00',photos:[],user_symptoms:['halitosis'],owner_trends:{gum_redness:'local',deposit_extent:'mild'}},{id:2,status:'completed',created_at:'2026-10-10T12:00:00',photos:[],user_symptoms:['halitosis','unilateral_chewing'],owner_trends:{gum_redness:'expanded',deposit_extent:'obvious'}},{id:99,status:'draft',created_at:'2026-10-11T12:00:00',photos:[],user_symptoms:[]}];
    const html=await renderToString(createSSRApp(PhotoComparison,{reports}));
    expect(html).not.toContain('记录 99');
    expect(html).toContain('相比以往范围扩大');
    expect(html).toContain('明显可见沉积');
    expect(html).toContain('较新记录新增勾选：</strong>单侧咀嚼');
    expect(html).toContain('未再勾选不代表症状已消失');
    expect(html).not.toMatch(/\d+%/);
  });

  it('记录护理允许暂停，显示渐进步骤而无惩罚性打卡',async()=>{
    const html=await renderToString(createSSRApp(CareRoutine,{dogId:12}));
    expect(get).toHaveBeenCalledWith('/dogs/12/care-logs');
    for(const text of ['先嗅闻','再尝试牙膏','短时刷外侧','今天暂停／休息','已疼痛、出血、松动或明显抗拒时停止'])expect(html).toContain(text);
    expect(html).not.toContain('连续打卡');
    expect(html).toContain('recommending-products/');
  });

  it('关联解释有全部节点和四块详情，不显示个体概率或治疗动作',async()=>{
    const html=await renderToString(createSSRApp(OralSystemGraph));
    for(const text of ['口臭','牙龈发红／出血','牙面沉积','单侧咀嚼','流涎增多','牙齿松动','进食／体重下降','心脏','肾脏','肝脏','糖尿病／内分泌','免疫／炎症','消化与营养','疼痛与行为'])expect(html).toContain(text);
    for(const text of ['已知关联是什么','证据强度','主人能观察什么','主人该做什么'])expect(html).toContain(text);
    expect(html).toContain('不表示已证明的因果');
    expect(html).not.toContain('拔牙');
    expect(html).not.toContain('麻醉');
    expect(html).not.toMatch(/\d+%/);
  });
});
