"""Grounded, question-led oral mass consultation; no simulated diagnosis."""
import re

SOURCES=[
 {'title':'ACVS：犬猫口腔肿瘤与诊断检查','url':'https://www.acvs.org/small-animal/oral-tumors/'},
 {'title':'MSD 兽医手册：犬口腔疾病','url':'https://www.msdvetmanual.com/dog-owners/digestive-disorders-of-dogs/disorders-of-the-mouth-in-dogs'}]

KNOWLEDGE='''口腔局部肿块可能与炎症、牙齿相关感染、牙龈增生或良恶性肿瘤有关。单凭文字、照片或仍能进食不能确定性质，不应给出概率排名。兽医通过口腔检查定位，按情况采用细胞学、组织活检及病理检查确定类型，影像用于了解累及范围。治疗选择和预后取决于病变类型与范围。家庭处理中避免挤压、刺破、刺激病变或自行给予人用止痛药。联系医院时提供部位、出现时间、变化、出血及进食吞咽情况。'''

def user_texts(question,observations):
    return [x['content'] for x in observations.get('history',[]) if x.get('role')=='user']+[question]

def positive(text,terms):
    """Conservative negation handling for common owner descriptions, not clinical NLP."""
    for term in terms:
        for match in re.finditer(re.escape(term),text):
            before=re.split(r'[，。；！？,;!?\n]',text[:match.start()])[-1][-7:]
            if re.search(r'(没有|并无|未见|无|不再|已经不|不是|不伴|否认|未出现|停止|止住|如果|假如|万一).*$',before): continue
            return True
    return False

def mass_consult(question,dog,observations):
    turns=user_texts(question,observations)
    symptoms='、'.join(observations.get('symptoms',[]))
    if not any(any(term in text for term in ['肿块','肿瘤','包块','肉疙瘩','鼓包','长了个包','长了一个包','增生','肿物']) for text in turns+[symptoms]): return None
    # Current explicit descriptions take precedence over earlier messages.
    latest=question+'，'+symptoms+'，'+observations.get('appetite','')
    urgent=positive(latest,['呼吸异常','呼吸困难','喘不过气','无法饮水','不能喝水','无法正常喝水','无法吞咽','不能吞咽','无法进食或饮水','无法正常进食或饮水','大量出血','出血不止','持续出血'])
    if not urgent:
        for earlier in reversed(turns[:-1]):
            unresolved=[term for term,updates in [('呼吸困难',['呼吸','喘']),('不能喝水',['喝水','饮水','吞咽']),('出血不止',['出血','止血'])] if not any(u in latest for u in updates)]
            if positive(earlier,unresolved):
                urgent=True;break
    lead='现在先联系急诊兽医，说明口腔肿块及呼吸、饮水或持续出血的问题；不要等待线上问答，也不要强喂、灌水或反复掰嘴。' if urgent else '新发现的口腔肿块值得尽快检查。今天联系有口腔诊疗能力的宠物医院，说明部位和症状，请医院安排就诊优先级；不要等它影响吃饭才处理。'
    possibilities='可能的方向包括牙龈炎性增生、牙齿相关感染，以及良性或恶性肿瘤。它们的处理方式不同，现有描述不足以给其中一种下结论，也不能按外观给出可靠的患癌概率。'
    exams='首诊先确认肿块来自牙龈、颊黏膜还是其他部位，并检查邻近牙齿。可直接问医生：“需要取样做细胞学或组织病理吗？需要牙科影像或其他影像了解范围吗？结果出来前怎样控制不适？”不是每只犬都需要同一套检查。'
    care='等待就诊时，暂停硬咀嚼物和病变处刷牙；不挤、不扎、不自行涂刺激性药物或使用人用止痛药。能自主吞咽时保留清水，食物质地询问医院。出现呼吸或吞咽困难、无法喝水、大量或持续出血时，立即急诊。'
    normal=not urgent and (any(x in question for x in ['能吃','还能吃','正常吃','吃饭正常','能喝','不疼','没有出血','没出血']) or observations.get('appetite')=='正常')
    if normal: lead='还能吃饭、能喝水或没有出血，只说明目前部分功能尚可，不能据此排除需要处理的病变。'+lead
    if any(x in question for x in ['什么病','是什么','癌','恶性','良性','肿瘤吗','可能是']): body=[possibilities,lead,exams,care]
    elif any(x in question for x in ['检查','挂什么','挂哪','医院','活检','病理']): body=[exams,lead,possibilities,care]
    elif any(x in question for x in ['药','怎么治','治疗','能治','手术','切掉']): body=[possibilities,'先明确病变类型和范围，再讨论针对感染、增生或肿瘤的方案。若已经有病理报告，可以提供结论、病变部位和医生方案，继续讨论护理、复查和需要向医生确认的问题。',lead,care]
    else: body=[lead,possibilities,exams,care]
    days=observations.get('duration_days')
    known=[]
    if dog: known.append('关联宠物：'+dog.name)
    if days is not None: known.append(f'已填写持续时间：{days} 天')
    # Preserve concrete follow-up details rather than replacing them with default form values.
    if len(turns)>1: known.append('本轮补充：'+question)
    if known: body.insert(1 if urgent else 0,'；'.join(known)+'。')
    questions=[]
    all_text='，'.join(turns)+'，'+symptoms
    if not any(x in all_text for x in ['喝水','饮水','吞咽','呼吸']): questions.append('现在能正常喝水和吞咽吗，有没有呼吸异常？')
    if not any(x in all_text for x in ['左','右','牙龈','舌','颊','下巴']): questions.append('肿块具体在口内牙龈、脸颊，还是下巴外侧？')
    elif days is None and not re.search(r'\d+\s*[天周月]|[一二三四五六七八九十两]+[天周月]',all_text): questions.append('第一次发现是什么时候，最近是否明显变大？')
    if questions: body.append('为判断下一步，还需确认：'+' '.join(questions[:2]))
    return {'answer':'\n\n'.join(body),'sources':SOURCES,'mode':'offline-knowledge','topic':'oral-mass','followup_questions':questions[:2],'reply_options':['能正常喝水和吞咽，没有呼吸异常','无法正常喝水或吞咽','肿块最近明显变大'],'disclaimer':'依据公开兽医资料的就诊与护理参考；病变性质由临床检查确认。'}
