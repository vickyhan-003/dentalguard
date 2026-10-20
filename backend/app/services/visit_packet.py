"""Plain editable visit notes. Owner reports and image observations stay separate."""
import io
import json
from pathlib import Path

SYMPTOMS = {'halitosis':'口臭明显增加','bleeding':'牙龈或口腔出血','drooling':'流涎增加',
 'food_difficulty':'掉食或拒绝硬食','unilateral_chewing':'偏侧咀嚼','oral_pain':'触碰口部疼痛',
 'facial_swelling':'面部肿胀','visible_mass':'可见口腔肿块','traumatic_fracture':'外伤后牙齿断裂',
 'cannot_eat_or_drink':'无法正常进食或饮水','breathing_abnormal':'呼吸异常'}
SYMPTOMS.update({'food_shifting':'食物在两侧间移动','rotten_breath':'口臭变为腐烂样','appetite_decrease':'进食下降','weight_loss':'体重下降','loose_teeth':'牙齿明显松动','visible_deposits':'可见黄褐色牙垢'})
VIEWS = {'front':'正面门齿','left':'左侧牙列','right':'右侧牙列'}
FINDINGS = {'yellow_brown_deposit':'牙面沉积','gingival_redness':'牙龈发红','visible_bleeding':'可见出血',
 'suspected_fracture':'疑似断牙','suspected_mass_or_ulcer':'疑似肿块或溃疡',
 'missing_or_misaligned_tooth':'牙齿缺失或排列变化','other_visible_change':'其他可见变化'}

def safe_image_path(image, upload_root):
    """Resolve stored files without allowing stale or escaped upload paths."""
    try:
        root = Path(upload_root).resolve(strict=True)
        path = Path(image.original_path).resolve(strict=True)
        return path if path.is_relative_to(root) and path.is_file() else None
    except (AttributeError, TypeError, ValueError, OSError, RuntimeError):
        return None

def report_context(report):
    return {'id':report['id'],'created_at':str(report['created_at']),
      'owner_symptoms':[SYMPTOMS[k] for k in report['user_symptoms']],
      'duration_days':report['duration_days'],'image_analysis_state':report['image_analysis_state'],
      'image_observations':report['visible_findings'] if report['image_analysis_state'] not in {'demo','unavailable'} else [],
      'recommended_action':report['recommended_action'],'owner_transcribed_vet_notes':{key:report['followup'].get(key) for key in ['diagnosis','procedure','vet_notes','provenance'] if key in report['followup']},
      'visit_preparation':report['visit_preparation']}

def create_visit_docx(screening, dog, report, upload_root):
    """An editable, unbranded Word note, not an AI diagnosis or a poster."""
    from docx import Document
    from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
    from docx.shared import Inches, Pt, RGBColor
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    from PIL import Image as PILImage
    doc = Document()
    section = doc.sections[0]
    section.page_width,section.page_height=Inches(8.5),Inches(11)
    section.top_margin=section.bottom_margin=Inches(.7)
    section.left_margin=section.right_margin=Inches(.8)
    for name,size in [('Normal',11),('Title',18),('Heading 1',13),('Heading 2',11)]:
        style=doc.styles[name];style.font.name='SimSun';style.font.size=Pt(size);style.font.color.rgb=RGBColor(0,0,0)
        style.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'SimSun')
        style.paragraph_format.space_after=Pt(6)
        style.paragraph_format.line_spacing=1.15
    for name in ('Heading 1','Heading 2'):
        doc.styles[name].paragraph_format.space_before=Pt(10)
        doc.styles[name].paragraph_format.keep_with_next=True
    doc.core_properties.author='';doc.core_properties.last_modified_by=''
    doc.core_properties.title='宠物就诊沟通单'
    doc.add_paragraph('宠物就诊沟通单','Title')
    doc.add_paragraph('供主人向接诊兽医说明情况。主人记录、系统图片观察与主人转录的医院信息分别列示，不能视为确诊病历。')
    def display(value): return str(value) if value not in (None, '') else '未填写'
    def field(label,value):
        paragraph=doc.add_paragraph()
        paragraph.add_run(label+'：').bold=True
        paragraph.add_run(display(value))
        return paragraph
    def basic_table(records):
        table=doc.add_table(rows=0,cols=2);table.autofit=False
        table.columns[0].width=Inches(1.8);table.columns[1].width=Inches(4.9)
        for label,value in records:
            cells=table.add_row().cells;cells[0].text=label;cells[1].text=display(value)
        style_table(table)
        return table
    def style_table(table, header=False):
        for idx,row in enumerate(table.rows):
            # Keep each record intact while still allowing the table to span pages.
            keep=OxmlElement('w:cantSplit');row._tr.get_or_add_trPr().append(keep)
            for cell in row.cells:
                cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
                props=cell._tc.get_or_add_tcPr();borders=OxmlElement('w:tcBorders')
                for edge in ('top','left','bottom','right'):
                    border=OxmlElement('w:'+edge);border.set(qn('w:val'),'single');border.set(qn('w:sz'),'4');border.set(qn('w:color'),'D9D9D9');borders.append(border)
                props.append(borders)
                margins=OxmlElement('w:tcMar')
                for edge in ('top','left','bottom','right'):
                    margin=OxmlElement('w:'+edge);margin.set(qn('w:w'),'85');margin.set(qn('w:type'),'dxa');margins.append(margin)
                props.append(margins)
                for paragraph in cell.paragraphs:
                    paragraph.paragraph_format.space_after=Pt(2)
                if header and idx==0:
                    shade=OxmlElement('w:shd');shade.set(qn('w:fill'),'EEEEEE');props.append(shade)
                    for paragraph in cell.paragraphs:
                        for run in paragraph.runs: run.bold=True
        if header:
            repeat=OxmlElement('w:tblHeader');table.rows[0]._tr.get_or_add_trPr().append(repeat)
    prep=report.get('visit_preparation') or {}
    born=getattr(dog,'birth_date',None)
    recorded=getattr(screening,'created_at',None)
    record_date=recorded.date() if hasattr(recorded,'date') else None
    age=None
    if born and record_date and born<=record_date:
        years=record_date.year-born.year-((record_date.month,record_date.day)<(born.month,born.day))
        age=f'{years} 岁（按记录日期计算）'
    sex={'male':'公','female':'母'}.get(getattr(dog,'sex','unknown'),'未填写')
    neuter={'yes':'已绝育','neutered':'已绝育','no':'未绝育','intact':'未绝育'}.get(getattr(dog,'neuter_status','unknown'),'未填写')
    basic_table([('宠物姓名',dog.name),('品种',dog.breed),('出生日期',born),('年龄',age),('性别',sex),('绝育情况',neuter),
        ('档案体重',f'{dog.weight_kg} kg' if dog.weight_kg else None),('最近洁牙日期',getattr(dog,'last_cleaning_date',None)),
        ('系统记录时间 UTC',str(recorded)[:19] if recorded else None),('筛查记录编号',screening.id)])
    doc.add_heading('主人描述',1)
    field('本次主要担心',prep.get('chief_complaint'))
    field('首次发现日期',prep.get('onset_date'));field('持续天数',report['duration_days'])
    field('变化过程',prep.get('progression'));field('近期食欲和进食变化',prep.get('appetite'))
    table=doc.add_table(rows=1,cols=2);table.autofit=False
    table.columns[0].width=Inches(3.8);table.columns[1].width=Inches(2.9)
    table.rows[0].cells[0].text='问卷项目';table.rows[0].cells[1].text='主人填写情况'
    for key in report.get('user_symptoms',[]):
        cells=table.add_row().cells;cells[0].text=SYMPTOMS.get(key,key);cells[1].text='主人已勾选'
    if len(table.rows)==1:
        cells=table.add_row().cells;cells[0].text='口腔信号';cells[1].text='未勾选异常信号' if screening.questionnaire else '未填写问卷'
    style_table(table,header=True)
    doc.add_paragraph('这里只列出主人勾选的信号。未勾选不等于已排除异常；不确定的信息请就诊时补充。')
    trends=report.get('owner_trends') or {}
    field('主人观察的牙龈发红范围',{'unknown':'未确认','not_noticed':'未注意到','local':'局部','expanded':'范围扩大'}.get(trends.get('gum_redness'),'未记录'))
    field('主人观察的牙垢程度',{'unknown':'未确认','not_noticed':'未注意到','mild':'轻度可见','obvious':'明显可见'}.get(trends.get('deposit_extent'),'未记录'))
    doc.add_heading('既往情况和当前用药',1)
    field('主人填写的全身病史和医疗备注',dog.medical_notes);field('主人填写的牙科史',dog.dental_history)
    field('当前用药及过敏信息',prep.get('medications'))
    field('近期体重变化',prep.get('weight_change'));field('近期饮水变化',prep.get('water_change'))
    doc.add_heading('希望向医生确认的问题',1)
    for index,question in enumerate(prep.get('questions') or ['未填写'],1): field(str(index),question)
    doc.add_heading('图片观察与分流记录',1)
    field('图片分析状态',{'demo':'演示模式，无真实图片识别结果','unavailable':'识别未成功返回','incomplete':'资料覆盖不完整','complete':'已返回图片观察','not_started':'尚未分析'}.get(report['image_analysis_state'],'未完成'))
    if report['image_analysis_state'] not in {'demo','unavailable'}:
        for finding in report['visible_findings']:
            field('系统图片观察 '+FINDINGS.get(finding['type'],finding['type']),f"{finding['location']}；{finding['evidence']}")
    field('系统分流提示',report['recommended_action'])
    doc.add_paragraph('图片初筛不能替代兽医口腔检查，不能判断牙龈下方附着丧失和骨丢失。确诊需由兽医结合牙周探诊和口腔 X 线检查。')
    if report['followup']:
        doc.add_heading('主人转录的就诊记录',1)
        field('原医院医嘱',report['followup'].get('vet_notes'))
        diagnoses={'gingivitis':'牙龈炎','periodontal':'牙周病','fracture':'牙齿断裂','mass':'口腔肿块或病变','other':'其他或待明确'}
        field('兽医告知的诊断',diagnoses.get(report['followup'].get('diagnosis'),'未填写'))
        procedures={'none':'未记录处置','cleaning':'专业洁治','extraction':'拔牙','surgery':'口腔手术'}
        field('主人转录的既往处置',procedures.get(report['followup'].get('procedure'),'未填写'))
        doc.add_paragraph('以上由主人转录，平台未核验原医院病历，不据此生成治疗决定。')
    if any(safe_image_path(image,upload_root) for image in screening.images):
        doc.add_page_break()
    doc.add_heading('照片附件',1)
    doc.add_paragraph('以下为本次上传照片，方向按上传槽位标记。记录日期不等于拍摄日期；未提供拍摄时间。照片缺失或不清晰不应延误就医。')
    rendered_photos=0
    for view,label in VIEWS.items():
        image=next((i for i in screening.images if i.view==view),None)
        path=safe_image_path(image,upload_root) if image else None
        if not path:
            field(label,'未上传或原文件不可用');continue
        if rendered_photos==2: doc.add_page_break()
        doc.add_heading(label,2)
        quality={'acceptable':'通过基础质检','warning':'需留意质量问题','rejected':'未通过基础质检'}.get(image.quality_status,'质检状态未知')
        paragraph=field('上传图片质检',quality+'；'+(getattr(image,'issues','') or '无额外质检备注'))
        paragraph.paragraph_format.keep_with_next=True
        try:
            with PILImage.open(path) as photo: width,height=photo.size
            scale=min(6.5/width,2.85/height)
            run=doc.add_paragraph().add_run();run.add_picture(str(path),width=Inches(width*scale),height=Inches(height*scale))
            run._r.xpath('.//wp:docPr')[0].set('descr',label+' 本次口腔照片')
            rendered_photos+=1
        except Exception:
            # Corrupt/unsupported files must not break the rest of the owner's note.
            doc.add_paragraph('图片文件无法读取，请单独携带原图。')
    output=io.BytesIO();doc.save(output);return output.getvalue()

def calendar_bytes(reminder,dog_name):
    from datetime import datetime, timedelta, timezone
    def esc(value): return str(value).replace('\\','\\\\').replace('\r\n','\n').replace('\r','\n').replace('\n','\\n').replace(';','\\;').replace(',','\\,')
    # Fold by UTF-8 octets, not characters, for Chinese calendar clients.
    lines=['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//DentalGuard//Care reminders//ZH','BEGIN:VEVENT',
      f'UID:dentalguard-reminder-{reminder.id}@local', 'DTSTAMP:'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'),
      'DTSTART;VALUE=DATE:'+reminder.due_date.strftime('%Y%m%d'),
      'DTEND;VALUE=DATE:'+(reminder.due_date+timedelta(days=1)).strftime('%Y%m%d'),
      'SUMMARY:'+esc(dog_name+' '+reminder.title),'DESCRIPTION:'+esc(reminder.notes or '按兽医医嘱安排；出现急症应直接联系医院，不等待此提醒。'),
      'STATUS:'+('CANCELLED' if reminder.status=='cancelled' else 'CONFIRMED'),'END:VEVENT','END:VCALENDAR']
    folded=[]
    for line in lines:
        part=''
        for char in line:
            if len((part+char).encode())>73: folded.append(part);part=' '
            part+=char
        folded.append(part)
    return ('\r\n'.join(folded)+'\r\n').encode('utf-8')
