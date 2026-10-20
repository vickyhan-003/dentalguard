"""Evidence-labelled observations and owner-entered veterinary follow-up plans."""
SOURCES=[{'title':'AAHA 犬猫牙科照护指南','url':'https://www.aaha.org/resources/2019-aaha-dental-care-guidelines-for-dogs-and-cats/'},{'title':'AAHA 牙周病分期标准','url':'https://www.aaha.org/resources/2019-aaha-dental-care-guidelines-for-dogs-and-cats/periodontal-disease-staging/'},{'title':'AAHA 出院沟通与家庭护理','url':'https://www.aaha.org/resources/2019-aaha-dental-care-guidelines-for-dogs-and-cats/discharge-discussion/'}]

def assessment(screening, dog):
    q=screening.questionnaire
    symptoms={name for name in ['halitosis','bleeding','drooling','food_difficulty','unilateral_chewing','oral_pain','facial_swelling','visible_mass','traumatic_fracture','cannot_eat_or_drink','breathing_abnormal'] if q and getattr(q,name)}
    findings={f.type for f in screening.findings}
    dimensions=[]
    groups=[('进食与饮水',{'food_difficulty','cannot_eat_or_drink'},set(),'记录食物质地、实际摄入量、饮水能力及有无吞咽困难。'),('疼痛与咀嚼',{'oral_pain','unilateral_chewing'},set(),'记录偏侧咀嚼、掉食和触碰抗拒；不要强行触碰疼痛位置。'),('牙龈与出血',{'bleeding'},{'gingival_redness','visible_bleeding'},'记录出血是否自行发生、持续多久；牙周分期需要探诊和牙科影像。'),('牙面沉积与口臭',{'halitosis'},{'yellow_brown_deposit'},'沉积外观不能代替牙周评估；不要自行刮除牙结石。'),('牙齿完整性',{'traumatic_fracture'},{'suspected_fracture','missing_or_misaligned_tooth'},'注明外伤时间、缺损位置和疼痛变化；保留同角度照片供兽医比较。'),('肿胀与局部病变',{'facial_swelling','visible_mass'},{'suspected_mass_or_ulcer'},'出现肿胀、肿块或不愈合病变应就诊；性质需由兽医进一步检查。')]
    for title,signs,types,note in groups:
        owner=bool(symptoms & signs); image=bool(findings & types)
        dimensions.append({'title':title,'status':'需兽医评估' if owner or image else ('未报告相关症状' if q else '信息不足'),'basis':'主人症状与照片观察' if owner and image else '主人症状' if owner else '照片可见观察' if image else '问卷记录，不代表已排除异常','detail':note})
    history='演示病例，未提供真实病史' if dog.is_demo else dog.medical_notes or '未填写'
    dimensions.append({'title':'全身状态与既往病史','status':'需结合病历评估','basis':'宠物档案','detail':f'既往病史：{history}；牙科史：{dog.dental_history or "未填写"}。老年犬检查前需告知当前用药和慢性病；请完整提供既往诊断与用药记录。'})
    good=len({i.view for i in screening.images if i.quality_status=='acceptable'})
    dimensions.append({'title':'评估完整性','status':'仅表面观察' if good==3 else '照片信息不足','basis':'影像质量与检查范围','detail':f'三个拍摄角度中 {good} 个合格。普通照片不能评估牙根、牙槽骨、牙周袋或完整口腔病变范围，不计算未经验证的疾病评分。'})
    urgent=screening.risk_level=='red'
    plan=[{'title':'当前就医安排','items':[screening.recommended_action,'呼吸异常、无法饮水、大量或持续出血、迅速加重的肿胀，应立即联系急诊兽医。' if urgent else '若出现进食饮水困难、呼吸异常、持续出血或明显疼痛，应提前联系兽医，不等待复拍。']},
          {'title':'检查前准备','items':['整理症状开始时间、变化速度、实际进食饮水量，以及同角度照片。','带上既往牙科病历、慢性病诊断、用药与补充剂清单；不要自行停药或自行决定禁食。','就诊时询问是否需要完整口腔检查、牙周探诊、牙科影像，并主动告知近期全身变化。']},
          {'title':'就诊前家庭处理','items':['犬只疼痛、出血或明显抗拒时停止刷牙与口部操作，减少口腔刺激。' if symptoms & {'oral_pain','bleeding','food_difficulty','cannot_eat_or_drink'} else '在犬只舒适、无疼痛出血且兽医认为适宜的前提下，使用宠物牙膏与软毛牙刷循序渐进清洁。','避免硬骨头、鹿角等坚硬咀嚼物；不要自行刮牙、拔牙或使用人用止痛药。','若仍可正常吞咽，询问兽医是否需要调整食物质地；不要强喂、强灌水。']},
          {'title':'复查与记录','items':['复查时间由临床发现、治疗内容与恢复情况决定；症状加重时提前联系医院。','记录每日进食、饮水、精神、出血和口部疼痛的变化。','接受治疗后，补充下方兽医诊断和处置情况，生成对应的护理核对单。']}]
    mass=bool(findings & {'suspected_mass_or_ulcer'} or symptoms & {'visible_mass','facial_swelling'})
    priority=[]
    if mass:
        priority=[{'title':f.location,'detail':f.evidence,'source':'照片可见观察'} for f in screening.findings if f.type=='suspected_mass_or_ulcer']
        if not priority: priority=[{'title':'主人报告的口腔肿块或面部肿胀','detail':'需结合位置、变化速度、出血及进食情况进行检查。','source':'主人描述'}]
        plan.insert(1,{'title':'针对肿块，联系医院时这样沟通','items':['说明病变在左侧或右侧、牙龈/颊侧/舌部等位置、首次发现日期、是否增大、出血或影响进食；附上安全拍摄的清晰照片。','询问是否需要口腔专科或肿瘤专科评估、组织取样及病理检查，是否需要影像了解局部范围。具体检查由接诊兽医选择。','不要挤压、刺破、反复触摸病变或使用腐蚀性药物；若进食仍舒适，向兽医确认等待就诊期间适宜的食物质地。','即使其他照片没有明显异常，也不能抵消这个局部发现；不依据照片判断良恶性。']})
        for section in plan:
            if section['title']=='就诊前家庭处理': section['items'][0]='有肿块或局部病变时，暂停病变处刷牙和咀嚼物，不反复摩擦；先向兽医确认可进行的清洁范围。'
    return {'dimensions':dimensions,'sections':plan,'sources':SOURCES,'priority_findings':priority}

def followup_plan(diagnosis, procedure, notes):
    items={
      'gingivitis':['请兽医确认炎症范围及是否存在牙周支持组织损伤；不要把牙龈发红自行等同于牙周病分期。','按兽医建议完成专业清洁后，待舒适且允许刷牙时建立每日牙菌斑控制；记录出血和口臭是否改善。'],
      'periodontal':['请记录兽医给出的牙周分期、受累牙位及牙科影像结论；分期不同，保留牙齿、牙周治疗或拔牙的安排不同。','家庭刷牙不能替代已形成病变的专业处理；治疗后按指定复诊时间评估愈合、舒适度和清洁方案。'],
      'fracture':['与兽医确认断牙位置、是否累及牙髓及根尖；是否需要保牙、根管治疗、拔牙或专科转诊需结合影像决定。','避免继续啃咬硬物，不自行打磨断端或向牙洞内涂药；持续记录疼痛与进食变化。'],
      'mass':['确认是否安排组织取样、病理检查或影像，以及结果回报时间；外观和照片不能确定良恶性。','不要挤压、摩擦病变或自行使用刺激性消毒剂；出血、吞咽或呼吸变化时及时联系医院。'],
      'other':['将完整诊断、检查结论及医嘱录入下方备注，复诊时带上病历。','如诊断尚未明确，询问下一步检查及结果回报时间，不依据照片自行选择治疗。']
    }[diagnosis]
    sections=[{'title':'针对诊断的后续重点','items':items}]
    if procedure in {'extraction','surgery'}:
        sections.append({'title':'拔牙或口腔手术后','items':['以出院单为准确认食物质地、活动限制、口腔清洁暂停区域与恢复时间；伤口未获允许前不刷、不碰、不提供咀嚼玩具。','按处方给药，记录给药时间和异常反应；不要自行加量、减量或加入人用药。','确认伤口复查日期。持续或大量出血、肿胀加重、明显疼痛、精神显著下降或无法饮水，应立即联系手术医院。']} )
    elif procedure=='cleaning':
        sections.append({'title':'专业洁治后','items':['核对出院说明中的牙位、额外治疗及用药；“洁牙”不一定只包含牙面清洁。','向兽医确认何时恢复刷牙及饮食；有拔牙或其他口腔处置时，按相应术后医嘱执行。']})
    else:
        sections.append({'title':'尚未处置或等待检查','items':['明确预约日期、等待期间的饮食和清洁要求，并询问出现哪些变化需要提前就诊。','持续关注进食饮水、疼痛和出血；未获得处方前不自行用药。']})
    sections.append({'title':'复诊时核对','items':['是否恢复正常进食、舒适咀嚼和日常活动；是否仍有出血、口臭或触碰疼痛。','确认下一次口腔复查时间，以及适合当前牙齿状态的刷牙和口腔用品。']})
    return {'diagnosis':diagnosis,'procedure':procedure,'vet_notes':notes,'provenance':'主人录入的兽医诊断与处置，平台未核验病历','sections':sections,'sources':SOURCES,'priority':'原医院个体化医嘱优先；以下为护理沟通核对单，不更改处方或治疗方案。'}
