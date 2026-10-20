from dataclasses import dataclass
from .assistant_policy import RED_REFERRAL

@dataclass
class RiskResult:
    level: str
    action: str
    rules: list[tuple[str, int, str]]

ACTIONS = {
 "red":RED_REFERRAL,
 "orange":"建议在 3～7 天内预约兽医口腔检查。",
 "yellow":"改善家庭护理，2～4 周复拍，并按常规进行兽医检查。",
 "green":"继续日常护理与常规兽医检查；照片不能排除隐藏病变。",
 "gray":"请按拍摄指引重新上传清晰照片；如有症状请联系兽医。"}

def evaluate(q, images, findings, analysis_failed=False):
    rules=[]
    if q:
        for field,reason in {"cannot_eat_or_drink":"无法正常进食或饮水","facial_swelling":"面部明显肿胀","visible_mass":"可见疑似口腔肿块","breathing_abnormal":"呼吸异常"}.items():
            if getattr(q, field): rules.append(("RED_"+field.upper(),100,reason))
        if q.bleeding: rules.append(("RED_PERSISTENT_BLEEDING" if (q.duration_days or 0)>=1 else 'RED_BLEEDING',100,"报告口腔出血，应尽快联系医院核实"))
        for field,reason in {'loose_teeth':'牙齿明显松动','appetite_decrease':'进食下降','weight_loss':'体重下降'}.items():
            if getattr(q,field,False): rules.append(('RED_'+field.upper(),100,reason+'，不能仅归因于衰老或口腔问题'))
        if q.traumatic_fracture and (q.oral_pain or q.bleeding): rules.append(("RED_TRAUMA",100,"外伤断牙并伴疼痛或出血"))
        if sum(bool(getattr(q,x)) for x in ["bleeding","food_difficulty","oral_pain","facial_swelling","visible_mass"])>=3:
            rules.append(("RED_MULTIPLE",95,"多个高风险症状同时出现"))
    if rules: return RiskResult("red",ACTIONS["red"],rules)
    masses=[f for f in findings if f.type=='suspected_mass_or_ulcer']
    if masses:
        major=any(f.severity=='severe' and getattr(f,'confidence','low')!='low' for f in masses)
        return RiskResult('red' if major else 'orange',
            '照片记录到明显的疑似口腔肿块或溃疡，请今天联系医院说明情况，优先安排口腔专科检查。呼吸、吞咽受影响或持续出血时立即急诊。' if major else '照片记录到疑似口腔肿块或溃疡，请尽快联系兽医安排检查，不要仅靠复拍观察；出现出血、吞咽困难或迅速增大时当天就医。',
            [('MASS_VISIBLE_PRIORITY',90 if major else 70,'疑似局部肿块或溃疡需单独评估，其他角度缺失不撤销就医建议')])
    if q and any(getattr(q,x,False) for x in ['oral_pain','food_difficulty','unilateral_chewing','traumatic_fracture','bleeding','food_shifting','drooling','rotten_breath','visible_deposits']):
        return RiskResult('orange','请尽快联系兽医预约口腔检查；出现进食饮水困难、持续出血或明显加重时当天就医。',[('ORANGE_FUNCTION_OR_PAIN',65,'存在疼痛、咀嚼或牙齿完整性相关症状，不能被正常照片排除')])
    if {i.view for i in images if i.quality_status=="acceptable"}!={"front","left","right"} or analysis_failed:
        return RiskResult("gray",ACTIONS["gray"],[("GRAY_QUALITY_OR_SERVICE",80,"三张必需照片未全部通过质检，或分析服务不可用")])
    types={f.type for f in findings}
    major=any(f.type=="yellow_brown_deposit" and f.severity in {"moderate","severe"} for f in findings)
    if types & {"gingival_redness","suspected_fracture","suspected_mass_or_ulcer"} or major or (q and q.halitosis and q.food_difficulty):
        return RiskResult("orange",ACTIONS["orange"],[("ORANGE_VISIBLE_OR_SYMPTOM",60,"发现需近期检查的可见异常或症状组合")])
    if findings: return RiskResult("yellow",ACTIONS["yellow"],[("YELLOW_MILD_FINDING",30,"照片中存在轻度可见变化")])
    return RiskResult("green",ACTIONS["green"],[("GREEN_ALL_CLEAR",10,"图片质量合格、无红旗症状且未见明确可见异常")])

