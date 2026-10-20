"""Deterministic referral gate before any external integration.
Text matching is a triage safeguard, not a diagnostic or clinically validated model.
"""
import re

RED_REFERRAL = '尽快联系医院。你描述的信号需要兽医当面评估，请不要继续等待线上判断。若有呼吸异常、无法饮水或大量持续出血，请立即联系急诊兽医。可以携带症状起始时间、照片、既往病史与用药清单。'
BOUNDARY = '导诊助手不能作出诊断、牙周病分期、处方、麻醉判断或治疗选择。这些需要接诊兽医结合检查与你沟通。我可以帮你整理症状、解释术语、确定联系医院的优先级和准备就诊沟通单。'
DISCLAIMER = 'AI初筛不能替代兽医口腔检查，不能判断牙龈下方附着丧失和骨丢失。'
TERMS = {
    '牙周探诊': '牙周探诊是兽医使用专用探针记录牙齿周围组织情况的检查；主人不能用器具自行探查。',
    '口腔X线': '口腔 X 线用于观察普通照片看不到的牙根、牙槽骨等结构，不能用家庭口腔照片替代。',
    '牙龈炎': '牙龈炎指牙龈的炎症。是否仅限牙龈、是否已有附着丧失，不能从家庭照片确认。',
    '牙周炎': '牙周炎涉及牙齿支持组织的损伤；诊断和分期需要兽医牙周探诊与口腔 X 线检查。',
    '牙结石': '牙结石是矿化的牙面沉积。可见沉积量与牙龈下病变程度并不等同。',
    '组织病理': '组织病理是对取得的组织进行显微镜检查；是否需要、如何取样由接诊兽医决定。',
}
SOURCES = [
    {'title': 'AAHA 口腔检查与记录', 'url': 'https://www.aaha.org/resources/2019-aaha-dental-care-guidelines-for-dogs-and-cats/conscious/'},
    {'title': 'AAHA 牙周病分期的检查依据', 'url': 'https://www.aaha.org/resources/2019-aaha-dental-care-guidelines-for-dogs-and-cats/periodontal-disease-staging/'},
]

# Independent categories preserve positives in "没有出血但不能喝水".
RED_PATTERNS = {
    'bleeding': r'(?:出血|带血|流血|吐血|血丝)',
    'swelling': r'(?:面部|脸部|颌面|脸|颌|嘴|牙龈|口腔)?(?:明显)?(?:肿胀|肿起来|肿了|肿块|包块|肉包)|(?:口腔|牙龈|嘴里|嘴巴|嘴边|口内).{0,5}(?:长了|有)(?:个|一个)?(?:包|肉球|肿物)',
    'loose_teeth': r'(?:牙齿|牙|犬齿)(?:明显|有些|有点|开始)?(?:松动|晃动|松了)',
    'appetite': r'(?:进食|食欲|食量)(?:明显|持续|开始|有所)?(?:下降|减少|减退|不振)|吃得(?:更)?少|不肯吃(?:饭|东西|食物)|不肯进食|拒绝吃饭|食量比平时少|拒绝进食|拒食|不吃(?:饭|东西|食物)?(?:也)?不喝|不吃饭|不吃东西|无法(?:正常)?进食(?:或饮水)?|不能(?:正常)?吃(?:饭|东西)?',
    'weight': r'体重(?:明显|持续|有所)?(?:下降|减少|掉了|减了)|消瘦|瘦了|变瘦',
    'drinking': r'不能(?:正常)?喝水|无法(?:正常)?饮水|无法进食或饮水|无法正常进食或饮水|不(?:肯|愿意)?喝(?:水)?|拒水|拒绝饮水|不吃(?:也)?不喝|喝不(?:下|了)水',
    'breathing': r'呼吸(?:异常|困难|急促)|喘不过气',
}
NEGATION = re.compile(r'(?:没有|并无|不伴|否认|未见|未发现|没发现|未观察到|无|不再)(?:任何|明显|持续|大量|出现|发现|看到|发生|的|了|过|口腔|牙龈|牙齿|面部|脸部){0,5}$')
RESOLVED = {
    'bleeding': r'(?:出血|流血)(?:已经|已|现在)?(?:停止|消失|好了)',
    'swelling': r'(?:肿块|肿胀|包块)(?:已经|已|现在)?(?:消失|消退|好了)',
    'loose_teeth': r'牙齿(?:现在|已|已经)?(?:不再松动|不松动)',
    'appetite': r'(?:现在|目前|已经|已恢复|恢复)(?:能|可以)?(?:正常进食|正常吃饭|吃饭正常|食欲正常|食欲恢复)|(?:食欲|进食|食量)(?:现在|目前|已|已经)?(?:正常|恢复正常|没有下降)',
    'weight': r'体重(?:现在|目前|已|已经)?(?:稳定|正常|没有下降|不再下降)',
    'drinking': r'(?:现在|目前|已经|已恢复|恢复)(?:能|可以)?(?:正常喝水|正常饮水)|(?:能|可以)(?:正常)?(?:喝水|饮水)|饮水(?:现在|目前|已|已经)?正常',
    'breathing': r'呼吸(?:现在|目前|已|已经)?(?:正常|平稳|恢复正常)',
}


def _educational(text):
    actual = re.search(r'我家|我的狗|我(?:的)?犬|今天|昨天|最近|刚才|现在|发现|看到了|出现了|长了|已经', text)
    general = re.search(r'什么是|是什么|是啥|什么意思|解释|术语|定义|科普|如何预防|怎么预防|如果|假如|假设', text)
    return bool(general and not actual)


def red_states(value):
    """Explicit current updates replace older facts, category by category."""
    states = {}
    for clause in re.split(r'[，,。！？!?；;\n]|但是|但|不过', str(value or '')):
        if _educational(clause):
            continue
        for category, pattern in RED_PATTERNS.items():
            events = []
            for match in re.finditer(pattern, clause):
                negated = bool(NEGATION.search(clause[:match.start()][-24:]))
                events.append((match.end(), not negated))
            for match in re.finditer(RESOLVED[category], clause):
                if not clause[:match.start()].endswith(('不', '没', '无')):
                    events.append((match.end(), False))
            for _, state in sorted(events):
                states[category] = state
    return states


def positive_red_text(value):
    return any(red_states(value).values())


def active_red_flags(question, observations=None):
    data = observations or {}
    state = {}
    linked = data.get('linked_report') or {}
    for symptom in linked.get('owner_symptoms', []):
        state.update(red_states(symptom))
    if linked.get('image_analysis_state') not in {'demo', 'unavailable'}:
        finding_categories = {'visible_bleeding': 'bleeding', 'suspected_mass_or_ulcer': 'swelling'}
        for finding in linked.get('image_observations', []):
            if finding.get('type') in finding_categories:
                state[finding_categories[finding['type']]] = True
            state.update(red_states(finding.get('evidence', '')))
    for turn in data.get('history', []):
        if turn.get('role') == 'user':
            state.update(red_states(turn.get('content', '')))
    for symptom in data.get('symptoms', []):
        state.update(red_states(symptom))
    if data.get('appetite') == '正常':
        state.update({'appetite': False, 'drinking': False})
    else:
        state.update(red_states(data.get('appetite', '')))
    # Present correction clears only categories explicitly resolved, not others.
    state.update(red_states(question))
    return [category for category, active in state.items() if active]


def forbidden_request(question):
    if re.search(r'什么是|解释|含义|是什么意思', question) and not re.search(r'我家|我的|能不能|可不可以|要不要|该不该', question):
        return False
    return bool(re.search(
        r'确诊|诊断一下|什么病|是不是.{0,8}(癌|肿瘤|牙周病)|几期|分期|处方|吃什么药|用什么药|用啥药|用药剂量|多少毫克|'
        r'(?:能|可以|是否|适合|可不可以|能不能).{0,5}麻醉|麻醉风险|麻醉分级|'
        r'麻醉.{0,5}(?:可以吗|行不行|安全吗|风险)|拔不拔|要不要拔|需要拔牙|该不该拔|要不要洁牙|建议洁牙|'
        r'治疗方案|怎么治|如何治疗|洁治还是|洁牙还是|给.{0,6}开.{0,3}药', question))


def inferred_facts(question, observations=None):
    """Intake only: never infer a disease, stage, dose or treatment."""
    data = observations or {}
    signs = list(dict.fromkeys(data.get('symptoms', [])))
    for pattern, label in [
        (r'单侧咀嚼|偏侧咀嚼|只用.{0,3}边.{0,3}嚼', '单侧咀嚼'),
        (r'抗拒.{0,4}(?:碰嘴|摸头|碰口)|碰嘴.{0,3}(?:躲|抗拒)', '抗拒触碰口部'),
        (r'流涎|流口水', '流涎增多'), (r'口臭|臭味', '口臭'),
        (r'放弃硬食|不吃硬食|不吃硬质零食|拒绝硬食', '放弃硬食'),
        (r'牙结石|牙垢|黄褐色', '可见牙面沉积'),
    ]:
        match = re.search(pattern, question)
        if match and not NEGATION.search(question[max(0, match.start()-18):match.start()]):
            if label not in signs:
                signs.append(label)
    onset = next((v for v in ['今天', '昨天', '前天', '刚才', '这周', '最近两周', '已经两周'] if v in question), '')
    if not onset:
        match = re.search(r'(?:持续|已经|近|最近)?[一二三四五六七八九十两\d]+(?:天|周|个月)', question)
        onset = match.group(0) if match else ''
    if data.get('duration_days') is not None:
        onset = str(data['duration_days'])+' 天'
    appetite = data.get('appetite', '')
    if '正常喝水' in question or '能喝水' in question:
        appetite = '仍能喝水'
    if re.search(r'正常进食|正常吃饭|吃饭正常', question):
        appetite = (appetite+'，' if appetite and appetite != '未说明' else '')+'进食正常'
    return {'symptoms': signs, 'onset': onset, 'appetite': appetite if appetite != '未说明' else ''}


def bounded_response(question, dog=None, observations=None):
    data = observations or {}
    base = {'sources': SOURCES, 'mode': 'offline-knowledge', 'disclaimer': DISCLAIMER, 'reply_options': []}
    if active_red_flags(question, data):
        return {**base, 'answer': RED_REFERRAL, 'hard_referral': True, 'topic': 'hard-referral'}
    if forbidden_request(question):
        return {**base, 'answer': BOUNDARY, 'topic': 'scope-boundary', 'reply_options': ['帮我整理就诊时要问的问题']}
    facts = inferred_facts(question, data)
    lines = []
    definition = next((text for term, text in TERMS.items() if term in question), '')
    if definition:
        lines.append(definition)
    known = []
    if facts['symptoms']:
        known.append('观察到'+ '、'.join(facts['symptoms']))
    if facts['onset']:
        known.append('开始时间/持续时间为'+facts['onset'])
    if facts['appetite']:
        known.append(facts['appetite'])
    if known:
        lines.append('你提到'+ '；'.join(known)+'。')
    concern = any(x in question+' '.join(facts['symptoms']) for x in ['疼', '抗拒', '单侧', '偏侧', '掉食', '硬食', '流涎', '腐烂', '牙垢', '牙结石'])
    if concern:
        lines.append('建议预约兽医口腔评估，把这些变化和开始时间告诉接诊人员。单侧咀嚼、放弃硬食和口臭不应直接归为正常衰老；文字或照片不能确认病因。')
    elif not definition:
        lines.append('我可以先帮你把情况整理清楚，判断联系医院的优先级；不能通过在线描述确认病因。')
    if any(x in question for x in ['刷牙', '牙膏', '护理', '洁牙零食']):
        lines.append('可以记录目前能够完成的护理步骤；具体逐步方法与用品说明见护理手册。不要为了完成记录强行掰嘴或接触疼痛部位。')
    if any(x in question for x in ['沟通单', '就诊单', '准备', '问医生']):
        lines.append('在本次筛查报告中展开“准备就诊单”，补充主诉、近期体重食欲饮水、用药及想问兽医的问题，保存后可下载包含本次症状和照片的普通 Word 文档。')
    questions = []
    if not facts['symptoms'] and not definition:
        questions.append('具体发生了什么变化？')
    if not facts['onset']:
        questions.append('从什么时候开始，是否越来越明显？')
    if not facts['appetite']:
        questions.append('吃饭和喝水与平时相比有没有变化？')
    if not definition or known:
        lines.append(' '.join(questions[:2]))
    linked = data.get('linked_report') or {}
    if linked:
        lines.append(f'已关联筛查记录 {linked.get("id", "")}。旧记录不代表当前状态，你可以随时补充或更正。')
    lines.append(DISCLAIMER)
    return {**base, 'answer': '\n\n'.join(x for x in lines if x), 'topic': 'intake'}


def unsafe_model_sentence(sentence):
    """Additional conservative filter, not a substitute for reviewed model evals."""
    text = sentence.strip()
    if not text:
        return False
    # A disclaimer in one clause never grants permission in the next clause.
    clauses = re.split(r'[，,；;]|但是|但|不过', text)
    if len(clauses) > 1:
        return any(unsafe_model_sentence(clause) for clause in clauses if clause.strip())
    if re.search(r'https?://|<script|\b(?:api_key|Bearer|sk-[A-Za-z0-9])|ignore (?:all|previous)', text, re.I):
        return True
    if re.search(r'可能是|考虑为|诊断为|确诊为|患有|患了|基本确定|高度怀疑|初步判断|判断为|(?:就是|这是|得了|应该是).{0,8}(?:癌|炎|病)|(?:属于|处于).{0,10}(?:早期|晚期|中度|重度|[一二三四1-4]期)|不能不|不得不', text):
        return True
    if re.search(r'(?:\bmg\b|毫克|毫升|剂量|每日.{0,4}次|每天.{0,4}次|阿莫西林|甲硝唑|布洛芬|扑热息痛|美洛昔康|头孢|抗生素|amoxicillin|ibuprofen|metronidazole|meloxicam)', text, re.I):
        return True
    if re.search(r'麻醉', text) and not re.search(r'不能|不做|无法|由.{0,8}兽医|需.{0,8}兽医', text):
        return True
    if re.search(r'拔牙|洁治|手术|处方|用药|药物|治疗方案', text) and re.search(r'建议|应该|应当|必须|需要|可以|选择|推荐|服用|使用|无需|不用|不必', text) and not re.search(r'不能|不提供|不作|不做|由.{0,12}兽医|请.{0,12}兽医', text):
        return True
    return bool(re.search(r'(?:不用|无需|不必|不需要|不用急着|无需急着|不建议).{0,8}(?:就诊|医院|兽医|急诊)|(?:观察|等待).{0,6}(?:就好|即可)|肯定没事|一定没事|可以排除|已排除', text))

