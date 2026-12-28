import base64
import json, uuid
import os

import httpx
from pathlib import Path
from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from sqlalchemy import text
from sqlalchemy.orm import Session, object_session
from .services.report_plan import assessment, followup_plan
from .schemas import FollowupIn, ReportObservationIn, VisitPreparationIn, ReminderUpdate, CareLogIn, AdminAccountCreate, AdminAccountUpdate, AdminPasswordIn
from .services.visit_packet import safe_image_path, create_visit_docx, report_context, calendar_bytes, SYMPTOMS
from .config import settings, UPLOAD_DIR, THUMB_DIR, DATA_DIR, RUNTIME_DIR
from .services import integrations
from .database import Base, engine, get_db
from .models import User, AuthSession, Dog, Screening, Image, Questionnaire, Finding, TriggeredRule, Reminder, CareLog
from .schemas import RegisterIn, LoginIn, AgentQuestion, DogCreate, DogOut, QuestionnaireIn, ReminderIn
from .services.auth import hash_password, verify_password, new_token
from .services.care_agent import load_knowledge, answer, stream_answer
from .services.image_quality import inspect_image
from .services.mock_vision import MockVisionProvider
from .services.multimodal_vision import OpenAICompatibleVisionProvider
from .services.risk_engine import evaluate

app=FastAPI(title="DentalGuard API",version="1.0.0",description="银龄犬口腔异常辅助筛查；不替代兽医诊断。")
app.add_middleware(CORSMiddleware,allow_origins=["http://localhost:5173","http://localhost:18080"],allow_methods=["*"],allow_headers=["*"])
security=HTTPBearer(auto_error=False)

@app.on_event("startup")
def startup():
    Base.metadata.create_all(engine)
    if settings.database_url.startswith("sqlite"):
        with engine.begin() as conn:
            columns={row[1] for row in conn.execute(text("PRAGMA table_info(dogs)"))}
            if "user_id" not in columns: conn.execute(text("ALTER TABLE dogs ADD COLUMN user_id INTEGER"))
            if "is_demo" not in columns: conn.execute(text("ALTER TABLE dogs ADD COLUMN is_demo BOOLEAN NOT NULL DEFAULT 0"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_dogs_user_id ON dogs(user_id)"))
            user_columns={row[1] for row in conn.execute(text('PRAGMA table_info(users)'))}
            if 'is_admin' not in user_columns: conn.execute(text('ALTER TABLE users ADD COLUMN is_admin BOOLEAN NOT NULL DEFAULT 0'))
            if 'is_active' not in user_columns: conn.execute(text('ALTER TABLE users ADD COLUMN is_active BOOLEAN NOT NULL DEFAULT 1'))
            screening_columns={row[1] for row in conn.execute(text('PRAGMA table_info(screenings)'))}
            if 'followup_json' not in screening_columns: conn.execute(text("ALTER TABLE screenings ADD COLUMN followup_json TEXT NOT NULL DEFAULT '{}'"))
            if 'visit_json' not in screening_columns: conn.execute(text("ALTER TABLE screenings ADD COLUMN visit_json TEXT NOT NULL DEFAULT '{}'"))
            reminder_columns={row[1] for row in conn.execute(text('PRAGMA table_info(reminders)'))}
            if 'title' not in reminder_columns: conn.execute(text("ALTER TABLE reminders ADD COLUMN title TEXT NOT NULL DEFAULT '复查记录'"))
            if 'notes' not in reminder_columns: conn.execute(text("ALTER TABLE reminders ADD COLUMN notes TEXT NOT NULL DEFAULT ''"))
            questionnaire_columns={row[1] for row in conn.execute(text('PRAGMA table_info(questionnaires)'))}
            for name in ['food_shifting','rotten_breath','appetite_decrease','weight_loss','loose_teeth','visible_deposits']:
                if name not in questionnaire_columns: conn.execute(text(f'ALTER TABLE questionnaires ADD COLUMN {name} BOOLEAN NOT NULL DEFAULT 0'))
            for name in ['gum_redness','deposit_extent']:
                if name not in questionnaire_columns: conn.execute(text(f"ALTER TABLE questionnaires ADD COLUMN {name} TEXT NOT NULL DEFAULT 'unknown'"))
    with engine.begin() as conn:
        conn.execute(text('CREATE TABLE IF NOT EXISTS consultations (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, dog_id INTEGER, payload TEXT NOT NULL, reply TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP)'))

def current_user(credentials:HTTPAuthorizationCredentials|None=Depends(security),db:Session=Depends(get_db)):
    if not credentials: raise HTTPException(401,"请先登录")
    session=db.get(AuthSession,credentials.credentials)
    user=db.get(User,session.user_id) if session else None
    if not user or not user.is_active: raise HTTPException(401,"登录已失效或账号已停用，请重新登录或联系管理员")
    return user

def owned_dog(dog_id:int,user:User,db:Session):
    value=db.query(Dog).filter(Dog.id==dog_id,Dog.user_id==user.id,Dog.is_demo==False).first()
    if not value: raise HTTPException(404,"未找到属于当前账号的宠物档案")
    return value

def owned_screening(screening_id:int,user:User,db:Session):
    value=db.query(Screening).join(Dog,Screening.dog_id==Dog.id).filter(Screening.id==screening_id,Dog.user_id==user.id,Dog.is_demo==False).first()
    if not value: raise HTTPException(404,"未找到属于当前账号的筛查记录")
    return value

@app.post("/api/v1/auth/register",status_code=201)
def register(data:RegisterIn,db:Session=Depends(get_db)):
    if db.query(User).filter_by(username=data.username).first(): raise HTTPException(409,"该账号已存在")
    if not data.username.strip(): raise HTTPException(422,'用户名不能为空')
    user=User(username=data.username,password_hash=hash_password(data.password),display_name=data.username);db.add(user);db.flush();token=new_token();db.add(AuthSession(token=token,user_id=user.id));db.commit()
    return {"token":token,"user":{"id":user.id,"username":user.username,"display_name":user.display_name}}

@app.post("/api/v1/auth/login")
def login(data:LoginIn,db:Session=Depends(get_db)):
    user=db.query(User).filter_by(username=data.username).first()
    if not user or not verify_password(data.password,user.password_hash): raise HTTPException(401,"账号或密码不正确")
    if not user.is_active: raise HTTPException(403,'账号已停用，请联系管理员')
    token=new_token();db.add(AuthSession(token=token,user_id=user.id));db.commit();return {"token":token,"user":{"id":user.id,"username":user.username,"display_name":user.display_name}}

@app.get("/api/v1/auth/me")
def me(user:User=Depends(current_user)):return {"id":user.id,"username":user.username,"display_name":user.display_name,"is_admin":user.is_admin}

def admin(user:User=Depends(current_user)):
    if not user.is_admin: raise HTTPException(403,'仅管理员可配置服务')
    return user

@app.get('/api/v1/admin/accounts')
def admin_accounts(user:User=Depends(admin),db:Session=Depends(get_db)):
    return [{**{key:getattr(account,key) for key in ['id','username','display_name','is_admin','is_active','created_at']},'pet_count':db.query(Dog).filter_by(user_id=account.id,is_demo=False).count()} for account in db.query(User).order_by(User.id).all()]

@app.post('/api/v1/admin/accounts',status_code=201)
def admin_create_account(data:AdminAccountCreate,user:User=Depends(admin),db:Session=Depends(get_db)):
    if not data.username.strip(): raise HTTPException(422,'用户名不能为空')
    if db.query(User).filter_by(username=data.username).first(): raise HTTPException(409,'该账号已存在')
    account=User(username=data.username,display_name=data.username,password_hash=hash_password(data.password),is_admin=data.is_admin,is_active=True)
    db.add(account);db.commit();return {'id':account.id,'username':account.username}

@app.patch('/api/v1/admin/accounts/{account_id}')
def admin_update_account(account_id:int,data:AdminAccountUpdate,user:User=Depends(admin),db:Session=Depends(get_db)):
    account=db.get(User,account_id)
    if not account: raise HTTPException(404,'账号不存在')
    if account.id==user.id: raise HTTPException(422,'不能在账号管理中停用或更改当前管理员的权限')
    if account.is_admin and account.is_active and (data.is_admin is False or data.is_active is False):
        if db.query(User).filter_by(is_admin=True,is_active=True).count()<=1: raise HTTPException(422,'必须保留至少一个可用管理员')
    for key,value in data.model_dump(exclude_none=True).items(): setattr(account,key,value)
    if data.is_active is False or data.is_admin is not None:
        db.query(AuthSession).filter_by(user_id=account.id).delete()
    db.commit();return {'saved':True}

@app.post('/api/v1/admin/accounts/{account_id}/password')
def admin_reset_password(account_id:int,data:AdminPasswordIn,user:User=Depends(admin),db:Session=Depends(get_db)):
    account=db.get(User,account_id)
    if not account: raise HTTPException(404,'账号不存在')
    if account.id==user.id: raise HTTPException(422,'不能在此重置当前管理员自己的密码')
    account.password_hash=hash_password(data.password);db.query(AuthSession).filter_by(user_id=account.id).delete();db.commit()
    return {'saved':True,'sessions_revoked':True}

@app.get('/api/v1/admin/integrations')
def get_integrations(user:User=Depends(admin)): return integrations.public()

@app.put('/api/v1/admin/integrations')
def put_integrations(values:dict,user:User=Depends(admin)):
    from urllib.parse import urlparse
    for field in ['agent_base_url','vision_base_url']:
        if values.get(field):
            parsed=urlparse(values[field])
            if parsed.scheme!='https' or not parsed.hostname or parsed.hostname in {'localhost','127.0.0.1','::1'}: raise HTTPException(422,'请输入公开 HTTPS API 地址')
    integrations.save(values)
    return integrations.public()

@app.get('/api/v1/team-logo')
def team_logo():
    path=RUNTIME_DIR/'team-logo.png'
    if not path.exists(): raise HTTPException(404,'尚未上传团队 Logo')
    return FileResponse(path)

@app.get('/api/v1/hospitals/search')
async def search_hospitals(city:str,user:User=Depends(current_user)):
    from .services.hospital_search import find_hospitals
    key=integrations.load().get('amap_api_key')
    if not key: return {'configured':False,'items':[]}
    if not city.strip() or len(city)>80: raise HTTPException(422,'请输入城市或区县')
    try:
        return await find_hospitals(city.strip(),key)
    except HTTPException: raise
    except Exception: raise HTTPException(502,'地图服务暂时不可用，请检查 Key 和配额')

@app.post("/api/v1/auth/logout",status_code=204)
def logout(credentials:HTTPAuthorizationCredentials=Depends(security),db:Session=Depends(get_db)):
    if credentials:
        value=db.get(AuthSession,credentials.credentials)
        if value:db.delete(value);db.commit()

@app.get("/api/v1/health")
def health(): return {"status":"ok","mode":settings.app_env,"vision_provider":settings.vision_provider}

@app.get("/api/v1/dogs",response_model=list[DogOut])
def dogs(user:User=Depends(current_user),db:Session=Depends(get_db)): return db.query(Dog).filter(Dog.user_id==user.id,Dog.is_demo==False).order_by(Dog.created_at.desc()).all()

@app.post("/api/v1/dogs",response_model=DogOut,status_code=201)
def create_dog(data:DogCreate,user:User=Depends(current_user),db:Session=Depends(get_db)):
    dog=Dog(**data.model_dump(),user_id=user.id,is_demo=False); db.add(dog); db.commit(); db.refresh(dog); return dog

@app.get("/api/v1/dogs/{dog_id}",response_model=DogOut)
def dog(dog_id:int,user:User=Depends(current_user),db:Session=Depends(get_db)): return owned_dog(dog_id,user,db)

@app.patch("/api/v1/dogs/{dog_id}",response_model=DogOut)
def patch_dog(dog_id:int,data:DogCreate,user:User=Depends(current_user),db:Session=Depends(get_db)):
    value=owned_dog(dog_id,user,db)
    for k,v in data.model_dump().items(): setattr(value,k,v)
    db.commit();db.refresh(value);return value

@app.delete("/api/v1/dogs/{dog_id}",status_code=204)
def delete_dog(dog_id:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    value=owned_dog(dog_id,user,db)
    db.delete(value);db.commit()

@app.post("/api/v1/screenings",status_code=201)
def create_screening(dog_id:int,case:str="",user:User=Depends(current_user),db:Session=Depends(get_db)):
    owned_dog(dog_id,user,db)
    s=Screening(dog_id=dog_id,model_provider=settings.vision_provider,model_version="mock-v1" if settings.vision_provider=="mock" else settings.vision_model,limitations_json=json.dumps({"case":case},ensure_ascii=False));db.add(s);db.commit();db.refresh(s);return {"id":s.id,"status":s.status}

@app.post("/api/v1/screenings/{screening_id}/images",status_code=201)
async def upload(screening_id:int,view:str=Form(...),file:UploadFile=File(...),user:User=Depends(current_user),db:Session=Depends(get_db)):
    if view not in {"front","left","right"}: raise HTTPException(422,"拍摄角度必须为 front、left 或 right")
    s=owned_screening(screening_id,user,db)
    content=await file.read()
    if len(content)>settings.max_upload_mb*1024*1024: raise HTTPException(413,"图片超过大小限制")
    try: q=inspect_image(content,file.content_type or "")
    except Exception as e: raise HTTPException(422,str(e))
    name=f"{uuid.uuid4().hex}.jpg"; original=UPLOAD_DIR/name; thumb=THUMB_DIR/name
    q.image.save(original,"JPEG",quality=92); q.image.copy().thumbnail((480,480)); q.image.save(thumb,"JPEG",quality=82)
    old=db.query(Image).filter_by(screening_id=screening_id,view=view).first()
    if old: db.delete(old);db.flush()
    item=Image(screening_id=screening_id,view=view,original_path=str(original),thumbnail_path=str(thumb),sha256=q.sha256,width=q.width,height=q.height,blur_score=q.blur,brightness_score=q.brightness,quality_status=q.status,issues="、".join(q.issues));db.add(item);db.commit();db.refresh(item)
    return {"id":item.id,"view":view,"quality_status":q.status,"issues":q.issues,"width":q.width,"height":q.height,"blur_score":round(q.blur,1),"brightness_score":round(q.brightness,1)}

@app.post("/api/v1/screenings/{screening_id}/questionnaire")
def questionnaire(screening_id:int,data:QuestionnaireIn,user:User=Depends(current_user),db:Session=Depends(get_db)):
    owned_screening(screening_id,user,db)
    q=db.get(Questionnaire,screening_id)
    if q:
        for k,v in data.model_dump().items(): setattr(q,k,v)
    else: q=Questionnaire(screening_id=screening_id,**data.model_dump());db.add(q)
    db.commit();return {"saved":True}

@app.post("/api/v1/screenings/{screening_id}/model-preview")
async def screening_model_preview(screening_id: int, user: User = Depends(current_user),
                                  db: Session = Depends(get_db)):
    screening = owned_screening(screening_id, user, db)
    url = os.environ.get("DENTALGUARD_SCREENING_MODEL_URL")
    if not url:
        return {"state": "unavailable"}
    images = {}
    for image in sorted(screening.images, key=lambda item: item.id, reverse=True):
        if image.view in images or image.view not in {"front", "left", "right"}:
            continue
        path = safe_image_path(image, UPLOAD_DIR)
        try:
            if path and path.stat().st_size <= 8 * 1024 * 1024:
                images[image.view] = base64.b64encode(path.read_bytes()).decode("ascii")
        except OSError:
            continue
    if not images:
        return {"state": "no_images"}
    try:
        async with httpx.AsyncClient(timeout=15, trust_env=False) as client:
            response = await client.post(url, json={"images": images})
            response.raise_for_status()
            return {"state": "ready", **response.json()}
    except (httpx.HTTPError, ValueError):
        return {"state": "unavailable"}


@app.post("/api/v1/screenings/{screening_id}/analyze")
async def analyze(screening_id:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    s=owned_screening(screening_id,user,db)
    db.query(Finding).filter_by(screening_id=screening_id).delete();db.query(TriggeredRule).filter_by(screening_id=screening_id).delete();db.flush()
    failed=False
    try:
        case=json.loads(s.limitations_json or "{}").get("case","")
        # Synthetic demo cases use virtual, explicitly labelled acceptable images
        # so the complete safety/report flow can be demonstrated without real photos.
        if case in {"green","orange","red"} and not s.images:
            for view in ("front","left","right"):
                db.add(Image(screening_id=s.id,view=view,original_path=f"synthetic-demo-{case}-{view}.jpg",thumbnail_path="",sha256=f"synthetic-{case}-{view}",width=1280,height=960,blur_score=180,brightness_score=128,quality_status="acceptable",issues="合成演示图片"))
            db.flush(); db.refresh(s)
        vision_config=integrations.load()
        selected_provider=vision_config.get('vision_provider',settings.vision_provider)
        s.model_provider=selected_provider
        s.model_version=vision_config.get('vision_model',settings.vision_model) if selected_provider!='mock' else 'mock-v1'
        provider=MockVisionProvider() if selected_provider=="mock" else OpenAICompatibleVisionProvider()
        result=await provider.analyze([Path(i.original_path) for i in s.images],{"case":case,'views':{i.original_path:i.view for i in s.images}})
        s.limitations_json=json.dumps(result.limitations,ensure_ascii=False)
        for f in result.visible_findings: db.add(Finding(screening_id=s.id,**f.model_dump(),source="ai"))
        db.flush()
    except Exception: failed=True;s.limitations_json=json.dumps(["分析服务暂时不可用","无法观察牙龈下方、牙根及牙槽骨"],ensure_ascii=False)
    risk=evaluate(s.questionnaire,s.images,s.findings,failed or s.model_provider=='mock')
    s.risk_level=risk.level;s.recommended_action=risk.action;s.status="completed"
    for code,priority,reason in risk.rules: db.add(TriggeredRule(screening_id=s.id,rule_code=code,priority=priority,reason=reason))
    db.commit();return build_report(s)

def build_report(s):
    result={"id":s.id,"dog_id":s.dog_id,"status":s.status,"risk_level":s.risk_level,"recommended_action":s.recommended_action,"created_at":s.created_at,"image_quality":[{"view":i.view,"status":i.quality_status,"issues":i.issues} for i in s.images],"visible_findings":[{"type":f.type,"location":f.location,"severity":f.severity,"confidence":f.confidence,"evidence":f.evidence} for f in s.findings],"user_symptoms":([] if not s.questionnaire else [x for x in ["halitosis","bleeding","drooling","food_difficulty","unilateral_chewing","oral_pain","facial_swelling","visible_mass","traumatic_fracture","cannot_eat_or_drink","breathing_abnormal"] if getattr(s.questionnaire,x)]),"triggered_rules":[{"code":r.rule_code,"reason":r.reason} for r in s.rules],"limitations":json.loads(s.limitations_json or "[]"),"disclaimer":"本结果仅用于辅助筛查，不构成诊断，不能替代兽医检查。普通照片无法观察牙根、牙槽骨和牙龈下病变。"}
    result["care_plan"]=assessment(s,object_session(s).get(Dog,s.dog_id))
    result['analysis_provider']=s.model_provider
    limits=json.loads(s.limitations_json or '[]')
    result['image_analysis_state']='demo' if s.model_provider=='mock' else 'unavailable' if '分析服务暂时不可用' in limits else 'incomplete' if len({i.view for i in s.images if i.quality_status=='acceptable'})<3 else 'complete'
    if s.risk_level=='gray':
        if result['image_analysis_state']=='demo': result['recommended_action']='当前未启用真实图片识别，重拍不能解决这个限制。请先补充你实际看到的症状，按症状获取就医建议；管理员接入视觉模型后才能分析照片。'
        elif result['image_analysis_state']=='unavailable': result['recommended_action']='本次图片识别服务未返回结果，不能据此判断口腔状态。可以先补充症状获取就医建议，再检查服务配置或稍后重试。'
        else: result['recommended_action']='照片观察范围不足，暂不能完整评估。若已看到肿块、肿胀或进食困难，请直接补充下方症状，无需等待重拍后再获取建议。'
        result['care_plan']['sections'][0]['items'][0]=result['recommended_action']
        explanation={'demo':'没有真实图像识别结果：本次使用演示模式，不能判断照片中的病变。','unavailable':'图像识别服务未成功返回，不能把失败结果当成没有异常。','incomplete':'照片覆盖或质量不足，不能完整观察；已报告的症状仍独立用于分流。'}.get(result['image_analysis_state'],'本次资料不足以判断。')
        result['triggered_rules']=[{'code':'ASSESSMENT_LIMITATION','reason':explanation}]
    result['duration_days']=s.questionnaire.duration_days if s.questionnaire else None
    result['user_symptoms']=[key for key in SYMPTOMS if s.questionnaire and getattr(s.questionnaire,key,False)]
    result['owner_trends']={key:getattr(s.questionnaire,key,'unknown') for key in ['gum_redness','deposit_extent']}
    result['initial_screening']={'green':'未发现明显异常','yellow':'建议关注','orange':'建议尽快就诊','red':'建议尽快就诊','gray':'信息不足，无法给出图片初筛结论'}[s.risk_level]
    result['visit_preparation']=json.loads(s.visit_json or '{}')
    result['photos']=[{'id':i.id,'view':i.view,'quality_status':i.quality_status} for i in s.images]
    result["followup"]=json.loads(s.followup_json or "{}")
    result["is_demo"]=object_session(s).get(Dog,s.dog_id).is_demo
    if not result['is_demo'] and result['image_analysis_state'] != 'complete' and s.risk_level == 'green':
        result['initial_screening']='信息不足，无法给出图片初筛结论'
        result['risk_level']='gray'
        result['recommended_action']='本次没有完整可用的真实图片观察，不能据此认为没有异常。请记录实际症状；如有出血、肿胀、疼痛或进食变化，按症状联系兽医，不必等待重拍。'
    if result['is_demo']:
        result['initial_screening']='合成案例的示例行动，不是实际宠物的筛查结论'
    pet=object_session(s).get(Dog,s.dog_id)
    result['pet']={key:getattr(pet,key) for key in ['id','name','breed','birth_date','sex','neuter_status','weight_kg','medical_notes','dental_history','last_cleaning_date']}
    return result

@app.get("/api/v1/screenings/{screening_id}")
@app.get("/api/v1/screenings/{screening_id}/report")
def report(screening_id:int,user:User=Depends(current_user),db:Session=Depends(get_db)): return build_report(owned_screening(screening_id,user,db))

@app.post('/api/v1/screenings/{screening_id}/followup')
def save_followup(screening_id:int,data:FollowupIn,user:User=Depends(current_user),db:Session=Depends(get_db)):
    s=owned_screening(screening_id,user,db)
    s.followup_json=json.dumps(followup_plan(data.diagnosis,data.procedure,data.vet_notes),ensure_ascii=False)
    db.commit()
    return build_report(s)

@app.post('/api/v1/screenings/{screening_id}/observations')
def add_report_observation(screening_id:int,data:ReportObservationIn,user:User=Depends(current_user),db:Session=Depends(get_db)):
    s=owned_screening(screening_id,user,db)
    q=s.questionnaire
    if not q:
        q=Questionnaire(screening_id=s.id);db.add(q);db.flush();db.refresh(s)
    setattr(q,data.symptom,True)
    db.flush()
    risk=evaluate(q,s.images,s.findings,s.model_provider=='mock' or '分析服务暂时不可用' in json.loads(s.limitations_json or '[]'))
    s.risk_level=risk.level;s.recommended_action=risk.action
    db.query(TriggeredRule).filter_by(screening_id=s.id).delete()
    for code,priority,reason in risk.rules: db.add(TriggeredRule(screening_id=s.id,rule_code=code,priority=priority,reason=reason))
    db.commit();db.refresh(s)
    return build_report(s)

@app.get("/api/v1/dogs/{dog_id}/timeline")
def timeline(dog_id:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    owned_dog(dog_id,user,db)
    return [build_report(s) for s in db.query(Screening).filter_by(dog_id=dog_id).order_by(Screening.created_at).all()]

@app.post("/api/v1/dogs/{dog_id}/reminders",status_code=201)
def reminder(dog_id:int,data:ReminderIn,user:User=Depends(current_user),db:Session=Depends(get_db)):
    owned_dog(dog_id,user,db)
    item=Reminder(dog_id=dog_id,**data.model_dump());db.add(item);db.commit();db.refresh(item);return reminder_out(item)

def reminder_out(item):
    return {key:getattr(item,key) for key in ['id','dog_id','due_date','type','title','notes','status']}

@app.get('/api/v1/dogs/{dog_id}/care-logs')
def care_logs(dog_id:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    owned_dog(dog_id,user,db)
    return [{'id':r.id,'date':r.date,'method':r.method,'notes':r.notes} for r in db.query(CareLog).filter_by(dog_id=dog_id).order_by(CareLog.date.desc(),CareLog.id.desc()).limit(90)]

@app.post('/api/v1/dogs/{dog_id}/care-logs',status_code=201)
def save_care_log(dog_id:int,data:CareLogIn,user:User=Depends(current_user),db:Session=Depends(get_db)):
    owned_dog(dog_id,user,db);item=CareLog(dog_id=dog_id,**data.model_dump());db.add(item);db.commit();return {'saved':True}

@app.get('/api/v1/reminders')
def reminders(dog_id:int|None=None,user:User=Depends(current_user),db:Session=Depends(get_db)):
    query=db.query(Reminder).join(Dog,Reminder.dog_id==Dog.id).filter(Dog.user_id==user.id,Dog.is_demo==False)
    if dog_id is not None:
        owned_dog(dog_id,user,db);query=query.filter(Reminder.dog_id==dog_id)
    return [reminder_out(r) for r in query.order_by(Reminder.due_date,Reminder.id).all()]

def owned_reminder(identifier,user,db):
    value=db.query(Reminder).join(Dog,Reminder.dog_id==Dog.id).filter(Reminder.id==identifier,Dog.user_id==user.id,Dog.is_demo==False).first()
    if not value: raise HTTPException(404,'未找到这项待办')
    return value

@app.patch('/api/v1/reminders/{identifier}')
def update_reminder(identifier:int,data:ReminderUpdate,user:User=Depends(current_user),db:Session=Depends(get_db)):
    item=owned_reminder(identifier,user,db)
    for key,value in data.model_dump(exclude_none=True).items(): setattr(item,key,value)
    db.commit();return reminder_out(item)

@app.get('/api/v1/reminders/{identifier}/calendar')
def reminder_calendar(identifier:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    from fastapi.responses import Response
    item=owned_reminder(identifier,user,db);dog=owned_dog(item.dog_id,user,db)
    return Response(calendar_bytes(item,dog.name),media_type='text/calendar',headers={'Content-Disposition':f'attachment; filename="reminder-{identifier}.ics"','Cache-Control':'no-store'})

@app.get('/api/v1/images/{image_id}/content')
def image_content(image_id:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    image=db.get(Image,image_id)
    if not image: raise HTTPException(404,'未找到图片')
    owned_screening(image.screening_id,user,db)
    path=safe_image_path(image,UPLOAD_DIR)
    if not path: raise HTTPException(404,'原图片不可用')
    return FileResponse(path,media_type='image/jpeg',headers={'Cache-Control':'no-store'})

@app.put('/api/v1/screenings/{screening_id}/visit-preparation')
def save_visit(screening_id:int,data:VisitPreparationIn,user:User=Depends(current_user),db:Session=Depends(get_db)):
    s=owned_screening(screening_id,user,db);s.visit_json=data.model_dump_json();db.commit();return build_report(s)

@app.get('/api/v1/screenings/{screening_id}/visit.docx')
def export_visit(screening_id:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    from fastapi.responses import Response
    s=owned_screening(screening_id,user,db);dog=owned_dog(s.dog_id,user,db)
    content=create_visit_docx(s,dog,build_report(s),UPLOAD_DIR)
    return Response(content,media_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document',headers={'Content-Disposition':f'attachment; filename="DentalGuard-visit-{s.id}.docx"','Cache-Control':'no-store'})

def consultation_context(data,user,db):
    context=data.model_dump(exclude={'question','dog_id'})
    dog=owned_dog(data.dog_id,user,db) if data.dog_id else None
    if data.screening_id is not None:
        s=owned_screening(data.screening_id,user,db)
        if dog and dog.id!=s.dog_id: raise HTTPException(422,'所选宠物与关联报告不一致')
        dog=owned_dog(s.dog_id,user,db);r=build_report(s)
        context['linked_report']=report_context(r)
        context['symptoms']=data.symptoms
        if data.duration_days is None: context['duration_days']=r['duration_days']
        if data.appetite=='未说明': context['appetite']=r['visit_preparation'].get('appetite') or '未说明'
    return dog,context

@app.get("/api/v1/datasets/morris/summary")
def summary():
    path=DATA_DIR/"processed"/"morris_summary.json"
    return json.loads(path.read_text("utf-8")) if path.exists() else {"available":False,"message":"尚未导入 Morris 数据；系统其余功能不受影响。"}

@app.get("/api/v1/knowledge/senior-care")
def senior_care():return load_knowledge()

@app.get("/api/v1/knowledge/evidence-library")
def evidence_library():
    path=Path(__file__).resolve().parent/"knowledge"/"evidence_library.json"
    return json.loads(path.read_text("utf-8"))

@app.post("/api/v1/agent/ask")
async def ask_agent(data:AgentQuestion,user:User=Depends(current_user),db:Session=Depends(get_db)):
    dog,context=consultation_context(data,user,db)
    reply=await answer(data.question,dog,context)
    db.execute(text('INSERT INTO consultations (user_id,dog_id,payload,reply) VALUES (:u,:d,:p,:r)'),{'u':user.id,'d':data.dog_id,'p':json.dumps(data.model_dump(),ensure_ascii=False),'r':json.dumps(reply,ensure_ascii=False)});db.commit()
    return reply

@app.get('/api/v1/agent/status')
def agent_status(user:User=Depends(current_user)):
    config=integrations.load()
    provider=config.get('agent_provider',settings.agent_provider)
    ready=provider!='offline' and bool(config.get('agent_api_key',settings.agent_api_key)) and bool(config.get('agent_model',settings.agent_model))
    return {'provider':provider,'configured':ready,'mode':'api' if ready else 'offline','connection_verified':False}

@app.get('/api/v1/agent/history')
def agent_history(user:User=Depends(current_user),db:Session=Depends(get_db)):
    rows=db.execute(text('SELECT id,payload,reply,created_at FROM consultations WHERE user_id=:u ORDER BY id DESC LIMIT 300'),{'u':user.id})
    result=[];seen=set()
    for r in rows:
        request=json.loads(r[1]);group=request.get('conversation_id') or str(r[0])
        if group in seen: continue
        seen.add(group);result.append({'id':r[0],'request':request,'reply':json.loads(r[2]),'created_at':r[3]})
        if len(result)==30: break
    return result

@app.delete('/api/v1/agent/history/{consultation_id}',status_code=204)
def delete_consultation(consultation_id:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    item=db.execute(text('SELECT id,payload FROM consultations WHERE id=:id AND user_id=:u'),{'id':consultation_id,'u':user.id}).first()
    if not item: raise HTTPException(404,'未找到属于当前账号的问诊记录')
    group=json.loads(item[1]).get('conversation_id')
    ids=[consultation_id]
    if group:
        ids=[row[0] for row in db.execute(text('SELECT id,payload FROM consultations WHERE user_id=:u'),{'u':user.id}) if json.loads(row[1]).get('conversation_id')==group]
    for identifier in ids: db.execute(text('DELETE FROM consultations WHERE id=:id AND user_id=:u'),{'id':identifier,'u':user.id})
    db.commit()

@app.post('/api/v1/agent/stream')
async def stream_consultation(data:AgentQuestion,user:User=Depends(current_user),db:Session=Depends(get_db)):
    dog,context=consultation_context(data,user,db)
    user_id=user.id
    async def events():
        try:
            async for event in stream_answer(data.question,dog,context):
                if event['type']=='done':
                    from .database import SessionLocal
                    with SessionLocal() as session:
                        row=session.execute(text('INSERT INTO consultations (user_id,dog_id,payload,reply) VALUES (:u,:d,:p,:r)'),{'u':user_id,'d':data.dog_id,'p':json.dumps(data.model_dump(),ensure_ascii=False),'r':json.dumps(event['reply'],ensure_ascii=False)})
                        session.commit();event['id']=row.lastrowid
                yield 'data: '+json.dumps(event,ensure_ascii=False)+'\n\n'
        except Exception:
            yield 'data: '+json.dumps({'type':'error','message':'连接中断，问诊记录可能未保存，请稍后检查历史记录。'},ensure_ascii=False)+'\n\n'
    return StreamingResponse(events(),media_type='text/event-stream',headers={'Cache-Control':'no-cache','X-Accel-Buffering':'no'})

@app.post("/api/v1/demo/cases/{kind}")
async def demo_case(kind:str,db:Session=Depends(get_db)):
    if kind not in {"green","orange","red"}:raise HTTPException(404,"没有这个演示病例")
    names={"green":"安安","orange":"橘子","red":"豆豆"};dog=Dog(name=names[kind],breed="金毛寻回犬",medical_notes="synthetic/demo",is_demo=True,user_id=None);db.add(dog);db.flush()
    s=Screening(dog_id=dog.id,model_provider="mock",model_version="mock-v1",limitations_json=json.dumps({"case":kind},ensure_ascii=False));db.add(s);db.flush()
    q=Questionnaire(screening_id=s.id,halitosis=kind=="orange",unilateral_chewing=kind=="orange",bleeding=kind=="red",cannot_eat_or_drink=kind=="red",duration_days=2 if kind=="red" else 0);db.add(q)
    for view in ("front","left","right"):db.add(Image(screening_id=s.id,view=view,original_path=f"synthetic-demo-{kind}-{view}.jpg",thumbnail_path="",sha256=f"synthetic-{kind}-{view}-{s.id}",width=1280,height=960,blur_score=180,brightness_score=128,quality_status="acceptable",issues="合成演示图片"))
    db.commit();db.refresh(s)
    result=await MockVisionProvider().analyze([Path(i.original_path) for i in s.images],{"case":kind});s.limitations_json=json.dumps(result.limitations,ensure_ascii=False)
    for f in result.visible_findings:db.add(Finding(screening_id=s.id,**f.model_dump(),source="ai"))
    db.flush();risk=evaluate(s.questionnaire,s.images,s.findings,False);s.risk_level=risk.level;s.recommended_action=risk.action;s.status="completed"
    for code,priority,reason in risk.rules:db.add(TriggeredRule(screening_id=s.id,rule_code=code,priority=priority,reason=reason))
    db.commit();db.refresh(s);return build_report(s)

